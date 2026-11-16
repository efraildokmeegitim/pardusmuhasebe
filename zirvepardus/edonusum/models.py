"""e-Dönüşüm ve Kamu Portalları Simülatörü veritabanı modelleri ve veri erişim katmanı.

GİB e-Beyanname, Dijital Vergi Dairesi, SGK İşveren Sistemi, Defter-Beyan Sistemi,
e-Defter ve e-Arşiv Fatura platformlarının gerçeğe uygun simülasyonunu yönetir.
ZirvePardus ana veritabanına zarar vermeden CREATE TABLE IF NOT EXISTS ile çalışır.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
import hashlib
import json
from pathlib import Path
import random
import sqlite3
from typing import Any
import uuid

from zirvepardus.db.repository import Repository, fmt_money


def init_edonusum_schema(conn: sqlite3.Connection) -> None:
    """e-Dönüşüm simülasyon tablolarını başlatır."""
    schema = """
    CREATE TABLE IF NOT EXISTS edonusum_ebeyanname_paketler (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        paket_adi TEXT NOT NULL,
        donem_ay INTEGER NOT NULL,
        donem_yil INTEGER NOT NULL,
        beyan_turu TEXT NOT NULL, -- KDV1, KDV2, MUHSGK, GECICI, BABS
        durum TEXT NOT NULL DEFAULT 'ONAY_BEKLIYOR', -- YUKLENDI, SEMATRON_HATALI, ONAY_BEKLIYOR, ONAYLANDI, IPTAL
        hata_mesaji TEXT DEFAULT '',
        xml_icerik TEXT DEFAULT '',
        onay_turu TEXT DEFAULT 'NORMAL', -- NORMAL, DZT, KSS, PSN, IHTIRAZI
        tahakkuk_no TEXT DEFAULT '',
        odenecek_vergi REAL NOT NULL DEFAULT 0.0,
        damga_vergisi REAL NOT NULL DEFAULT 584.20,
        toplam_tahakkuk REAL NOT NULL DEFAULT 0.0,
        vade_tarihi TEXT DEFAULT '',
        barkod TEXT DEFAULT '',
        yukleme_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
        onay_zamani TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS edonusum_esgk_kayitlar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        personel_id INTEGER DEFAULT NULL,
        islem_turu TEXT NOT NULL, -- ISE_GIRIS, ISTEN_AYRILIS
        tc_kimlik_no TEXT NOT NULL,
        ad_soyad TEXT NOT NULL,
        islem_tarihi TEXT NOT NULL,
        sigorta_kolu TEXT NOT NULL DEFAULT '01-Tüm Sigorta Kolları',
        meslek_kodu TEXT NOT NULL DEFAULT '4311.01',
        meslek_adi TEXT NOT NULL DEFAULT 'Muhasebeci / Muhasebe Meslek Elemanı',
        cikis_nedeni_kodu TEXT DEFAULT '',
        cikis_nedeni_aciklama TEXT DEFAULT '',
        eksik_gun_nedeni TEXT DEFAULT '',
        ucret REAL NOT NULL DEFAULT 26005.50,
        durum TEXT NOT NULL DEFAULT 'ONAYLANDI', -- ONAYLANDI, IPTAL
        barkod TEXT DEFAULT '',
        referans_no TEXT DEFAULT '',
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS edonusum_esgk_muhsgk_tahakkuk (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        donem_ay INTEGER NOT NULL,
        donem_yil INTEGER NOT NULL,
        belge_turu TEXT NOT NULL DEFAULT '01-Tüm Sigorta Kolları (Normal Çalışanlar)',
        toplam_sigortali_sayisi INTEGER NOT NULL DEFAULT 1,
        pek_tutari REAL NOT NULL DEFAULT 0.0,
        sgk_isci_payi REAL NOT NULL DEFAULT 0.0,
        sgk_isveren_payi REAL NOT NULL DEFAULT 0.0,
        issizlik_isci_payi REAL NOT NULL DEFAULT 0.0,
        issizlik_isveren_payi REAL NOT NULL DEFAULT 0.0,
        hazine_indirimi_5510 REAL NOT NULL DEFAULT 0.0,
        net_odenecek_sgk REAL NOT NULL DEFAULT 0.0,
        tahakkuk_fis_no TEXT DEFAULT '',
        barkod TEXT DEFAULT '',
        vade_tarihi TEXT DEFAULT '',
        durum TEXT NOT NULL DEFAULT 'ONAYLANDI',
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS edonusum_dijital_vd_tebligat (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        belge_turu TEXT NOT NULL, -- Ödeme Emri, İnceleme Yazısı, Vergi/Ceza İhbarnamesi, Düzeltme Fişi
        konu TEXT NOT NULL,
        gonderen_vd TEXT NOT NULL,
        teblig_tarihi TEXT NOT NULL,
        okunma_tarihi TEXT DEFAULT '',
        durum TEXT NOT NULL DEFAULT 'OKUNMADI', -- OKUNMADI, OKUNDU
        icerik_html TEXT NOT NULL,
        barkod TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS edonusum_dijital_vd_borclar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        vergi_kodu TEXT NOT NULL,
        vergi_adi TEXT NOT NULL,
        donem TEXT NOT NULL,
        vade_tarihi TEXT NOT NULL,
        asli_tutar REAL NOT NULL DEFAULT 0.0,
        gecikme_zammi REAL NOT NULL DEFAULT 0.0,
        odendi INTEGER NOT NULL DEFAULT 0,
        odeme_tarihi TEXT DEFAULT '',
        makbuz_no TEXT DEFAULT ''
    );

    CREATE TABLE IF NOT EXISTS edonusum_edefter_kayitlar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        donem_ay INTEGER NOT NULL,
        donem_yil INTEGER NOT NULL,
        defter_turu TEXT NOT NULL, -- YEVMİYE, KEBİR
        yevmiye_madde_baslangic INTEGER NOT NULL DEFAULT 1,
        yevmiye_madde_bitis INTEGER NOT NULL DEFAULT 1,
        toplam_borc REAL NOT NULL DEFAULT 0.0,
        toplam_alacak REAL NOT NULL DEFAULT 0.0,
        berat_xml TEXT DEFAULT '',
        berat_hash TEXT DEFAULT '',
        mali_muhur_imza_tarihi TEXT DEFAULT '',
        gib_onayli_berat_hash TEXT DEFAULT '',
        gib_onay_tarihi TEXT DEFAULT '',
        durum TEXT NOT NULL DEFAULT 'TASLAK', -- TASLAK, IMZALANDI, GIBE_GONDERILDI, GIB_ONAYLANDI
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS edonusum_earsiv_faturalar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        fatura_no TEXT NOT NULL,
        ettn TEXT NOT NULL,
        fatura_tarihi TEXT NOT NULL,
        alici_unvan TEXT NOT NULL,
        alici_vkn_tckn TEXT NOT NULL,
        vergi_dairesi TEXT DEFAULT '',
        fatura_turu TEXT NOT NULL DEFAULT 'SATIS', -- SATIS, IADE, TEVKIFAT, ISTISNA
        matrah REAL NOT NULL DEFAULT 0.0,
        kdv_orani REAL NOT NULL DEFAULT 20.0,
        kdv_tutar REAL NOT NULL DEFAULT 0.0,
        toplam_tutar REAL NOT NULL DEFAULT 0.0,
        durum TEXT NOT NULL DEFAULT 'TASLAK', -- TASLAK, GIB_IMZALANDI, IPTAL
        sms_dogrulama_kodu TEXT DEFAULT '',
        ubl_xml TEXT DEFAULT '',
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS edonusum_dbs_kayitlar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        kayit_turu TEXT NOT NULL, -- GELIR, GIDER, SABIT_KIYMET
        belge_turu TEXT NOT NULL DEFAULT 'Fatura',
        belge_tarihi TEXT NOT NULL,
        belge_no TEXT NOT NULL,
        aciklama TEXT DEFAULT '',
        kdv_orani REAL NOT NULL DEFAULT 20.0,
        tutar REAL NOT NULL DEFAULT 0.0,
        kdv_tutari REAL NOT NULL DEFAULT 0.0,
        stopaj_tutari REAL NOT NULL DEFAULT 0.0,
        toplam REAL NOT NULL DEFAULT 0.0,
        gonderim_durumu TEXT NOT NULL DEFAULT 'DBS_ONAYLI',
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS edonusum_edefter_bulut_yedekler (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        donem_yil INTEGER NOT NULL,
        donem_ay INTEGER NOT NULL,
        versiyon_no INTEGER NOT NULL DEFAULT 1,
        dosya_adi TEXT NOT NULL,
        yedekleme_turu TEXT NOT NULL DEFAULT 'BULUT_OTOMATIK', -- BULUT_OTOMATIK, MANUEL
        boyut_kb REAL NOT NULL DEFAULT 0.0,
        sha256 TEXT NOT NULL DEFAULT '',
        durum TEXT NOT NULL DEFAULT 'YEDEKLENDI', -- YEDEKLENDI, HATA, ARSIVLENDI
        yedek_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """
    conn.executescript(schema)
    conn.commit()


class EDonusumManager:
    """e-Dönüşüm simülatörü veri ve iş akışları yöneticisi."""

    def __init__(self, repo: Repository) -> None:
        self.repo = repo
        init_edonusum_schema(self.repo.conn)

    # ------------------------------------------------------------------
    # DEMO VE EĞİTİM VERİLERİ (Öğrenciler için ilk açılışta zengin ortam)
    # ------------------------------------------------------------------
    def ensure_seed_data(self, firma_id: int) -> None:
        """Eğitim ve sınav için başlangıç simülasyon kayıtlarını hazırlar."""
        firma = self.repo.get_firma(firma_id)
        if not firma:
            return

        # 1. e-Tebligatlar kontrolü
        cur = self.repo.conn.cursor()
        cur.execute("SELECT COUNT(*) FROM edonusum_dijital_vd_tebligat WHERE firma_id = ?", (firma_id,))
        if cur.fetchone()[0] == 0:
            vd = firma.get("vergi_dairesi") or "Karaköy Vergi Dairesi"
            tarih_bugun = date.today().strftime("%Y-%m-%d")
            tarih_dun = (date.today() - timedelta(days=2)).strftime("%Y-%m-%d")
            cur.execute(
                """
                INSERT INTO edonusum_dijital_vd_tebligat
                (firma_id, belge_turu, konu, gonderen_vd, teblig_tarihi, durum, icerik_html, barkod)
                VALUES (?, ?, ?, ?, ?, 'OKUNMADI', ?, ?)
                """,
                (
                    firma_id,
                    "Vergi İnceleme Başlama Bildirimi",
                    "2025 Yılı KDV ve Kurumlar Vergisi İadesi İncelemesi Hk.",
                    vd,
                    tarih_bugun,
                    f"<p>Sayın <b>{firma.get('unvan')}</b>,</p><p>213 sayılı VUK 134 ve müteakip maddeleri gereğince şirketinizin 2025 hesap dönemine ait defter ve belgelerinin incelenmesine başlanmıştır. 15 gün içinde ibrazı rica olunur.</p>",
                    f"TEB-{random.randint(10000000, 99999999)}",
                ),
            )
            cur.execute(
                """
                INSERT INTO edonusum_dijital_vd_tebligat
                (firma_id, belge_turu, konu, gonderen_vd, teblig_tarihi, durum, icerik_html, barkod)
                VALUES (?, ?, ?, ?, ?, 'OKUNMADI', ?, ?)
                """,
                (
                    firma_id,
                    "Ödeme Emri (6183 S.K. 55. Md)",
                    "2025/11 Dönemi Muhtasar ve Prim Hizmet Beyannamesi Tahakkuku",
                    vd,
                    tarih_dun,
                    f"<p>Sayın <b>{firma.get('unvan')}</b>,</p><p>Vadesinde ödenmemiş bulunan vergi borcunuz için 6183 sayılı Amme Alacaklarının Tahsil Usulü Hakkında Kanun uyarınca 7 gün içinde ödeme yapmanız veya mal bildiriminde bulunmanız gerekmektedir.</p>",
                    f"TEB-{random.randint(10000000, 99999999)}",
                ),
            )

        # 2. Borç bilgileri kontrolü
        cur.execute("SELECT COUNT(*) FROM edonusum_dijital_vd_borclar WHERE firma_id = ?", (firma_id,))
        if cur.fetchone()[0] == 0:
            cur.execute(
                """
                INSERT INTO edonusum_dijital_vd_borclar
                (firma_id, vergi_kodu, vergi_adi, donem, vade_tarihi, asli_tutar, gecikme_zammi, odendi)
                VALUES (?, '0015', 'Katma Değer Vergisi (KDV-1)', '2025/11', '2025-12-26', 14850.00, 742.50, 0)
                """,
                (firma_id,),
            )
            cur.execute(
                """
                INSERT INTO edonusum_dijital_vd_borclar
                (firma_id, vergi_kodu, vergi_adi, donem, vade_tarihi, asli_tutar, gecikme_zammi, odendi)
                VALUES (?, '1047', 'Damga Vergisi (Beyannameler)', '2025/11', '2025-12-26', 584.20, 29.21, 0)
                """,
                (firma_id,),
            )

        # 3. e-Beyanname taslak paket kontrolü
        cur.execute("SELECT COUNT(*) FROM edonusum_ebeyanname_paketler WHERE firma_id = ?", (firma_id,))
        if cur.fetchone()[0] == 0:
            ay = date.today().month
            yil = date.today().year
            cur.execute(
                """
                INSERT INTO edonusum_ebeyanname_paketler
                (firma_id, paket_adi, donem_ay, donem_yil, beyan_turu, durum, odenecek_vergi, damga_vergisi, toplam_tahakkuk, vade_tarihi, barkod)
                VALUES (?, ?, ?, ?, 'KDV1', 'ONAY_BEKLIYOR', 18450.00, 584.20, 19034.20, ?, ?)
                """,
                (
                    firma_id,
                    f"KDV1_{firma.get('kisa_kod')}_{yil}{ay:02d}.zip",
                    ay,
                    yil,
                    f"{yil}-{ay:02d}-26",
                    f"BEY-{random.randint(10000000, 99999999)}",
                ),
            )

        self.repo.conn.commit()

    # ------------------------------------------------------------------
    # GİB e-BEYANNAME PORTALI METODLARI
    # ------------------------------------------------------------------
    def list_ebeyanname_paketler(self, firma_id: int) -> list[dict[str, Any]]:
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            SELECT * FROM edonusum_ebeyanname_paketler
            WHERE firma_id = ?
            ORDER BY id DESC
            """,
            (firma_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def yukle_ebeyanname_paket(
        self,
        firma_id: int,
        paket_adi: str,
        donem_ay: int,
        donem_yil: int,
        beyan_turu: str,
        odenecek_vergi: float,
        damga_vergisi: float = 584.20,
        sematron_hatasi_var_mi: bool = False,
        hata_mesaji: str = "",
        xml_icerik: str = "",
    ) -> int:
        toplam = odenecek_vergi + damga_vergisi
        vade = f"{donem_yil}-{donem_ay:02d}-26"
        durum = "SEMATRON_HATALI" if sematron_hatasi_var_mi else "ONAY_BEKLIYOR"
        barkod = f"BEY-{random.randint(10000000, 99999999)}"

        cur = self.repo.conn.cursor()
        cur.execute(
            """
            INSERT INTO edonusum_ebeyanname_paketler
            (firma_id, paket_adi, donem_ay, donem_yil, beyan_turu, durum, hata_mesaji, xml_icerik,
             odenecek_vergi, damga_vergisi, toplam_tahakkuk, vade_tarihi, barkod)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id,
                paket_adi,
                donem_ay,
                donem_yil,
                beyan_turu,
                durum,
                hata_mesaji,
                xml_icerik,
                odenecek_vergi,
                damga_vergisi,
                toplam,
                vade,
                barkod,
            ),
        )
        self.repo.conn.commit()
        return cur.lastrowid

    def onayla_ebeyanname_paket(self, paket_id: int, onay_turu: str = "NORMAL") -> str:
        tahakkuk_no = f"THK-{datetime.now().strftime('%Y%m%d')}-{random.randint(1000, 9999)}"
        onay_zamani = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            UPDATE edonusum_ebeyanname_paketler
            SET durum = 'ONAYLANDI', onay_turu = ?, tahakkuk_no = ?, onay_zamani = ?
            WHERE id = ?
            """,
            (onay_turu, tahakkuk_no, onay_zamani, paket_id),
        )
        self.repo.conn.commit()
        return tahakkuk_no

    def sil_ebeyanname_paket(self, paket_id: int) -> None:
        cur = self.repo.conn.cursor()
        cur.execute("DELETE FROM edonusum_ebeyanname_paketler WHERE id = ?", (paket_id,))
        self.repo.conn.commit()

    # ------------------------------------------------------------------
    # SGK İŞVEREN SİSTEMİ (e-Sigorta) METODLARI
    # ------------------------------------------------------------------
    def list_esgk_kayitlar(self, firma_id: int) -> list[dict[str, Any]]:
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            SELECT * FROM edonusum_esgk_kayitlar
            WHERE firma_id = ?
            ORDER BY id DESC
            """,
            (firma_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def kaydet_esgk_bildirge(
        self,
        firma_id: int,
        islem_turu: str,
        tc_kimlik_no: str,
        ad_soyad: str,
        islem_tarihi: str,
        sigorta_kolu: str = "01-Tüm Sigorta Kolları",
        meslek_kodu: str = "4311.01",
        meslek_adi: str = "Muhasebeci / Muhasebe Meslek Elemanı",
        cikis_nedeni_kodu: str = "",
        cikis_nedeni_aciklama: str = "",
        eksik_gun_nedeni: str = "",
        ucret: float = 26005.50,
        personel_id: int | None = None,
    ) -> int:
        barkod = f"SGK-{random.randint(1000000000, 9999999999)}"
        ref_no = f"REF-{datetime.now().strftime('%Y%m%d%H%M')}-{random.randint(100, 999)}"
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            INSERT INTO edonusum_esgk_kayitlar
            (firma_id, personel_id, islem_turu, tc_kimlik_no, ad_soyad, islem_tarihi,
             sigorta_kolu, meslek_kodu, meslek_adi, cikis_nedeni_kodu, cikis_nedeni_aciklama,
             eksik_gun_nedeni, ucret, durum, barkod, referans_no)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ONAYLANDI', ?, ?)
            """,
            (
                firma_id,
                personel_id,
                islem_turu,
                tc_kimlik_no,
                ad_soyad,
                islem_tarihi,
                sigorta_kolu,
                meslek_kodu,
                meslek_adi,
                cikis_nedeni_kodu,
                cikis_nedeni_aciklama,
                eksik_gun_nedeni,
                ucret,
                barkod,
                ref_no,
            ),
        )
        self.repo.conn.commit()
        return cur.lastrowid

    def list_esgk_muhsgk_tahakkuklar(self, firma_id: int) -> list[dict[str, Any]]:
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            SELECT * FROM edonusum_esgk_muhsgk_tahakkuk
            WHERE firma_id = ?
            ORDER BY id DESC
            """,
            (firma_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def olustur_esgk_muhsgk_tahakkuk(
        self,
        firma_id: int,
        donem_ay: int,
        donem_yil: int,
        sigortali_sayisi: int,
        pek_tutari: float,
    ) -> int:
        isci_sgk = round(pek_tutari * 0.14, 2)
        isveren_sgk = round(pek_tutari * 0.205, 2)
        isci_issiz = round(pek_tutari * 0.01, 2)
        isveren_issiz = round(pek_tutari * 0.02, 2)
        hazine_5510 = round(pek_tutari * 0.05, 2)  # 5510 %5 prim teşviki indirimi
        net_sgk = round(isci_sgk + isveren_sgk + isci_issiz + isveren_issiz - hazine_5510, 2)

        fis_no = f"SGK-THK-{donem_yil}{donem_ay:02d}-{random.randint(1000, 9999)}"
        barkod = f"SGKTHK-{random.randint(10000000, 99999999)}"
        vade = f"{donem_yil}-{donem_ay:02d}-26"

        cur = self.repo.conn.cursor()
        cur.execute(
            """
            INSERT INTO edonusum_esgk_muhsgk_tahakkuk
            (firma_id, donem_ay, donem_yil, toplam_sigortali_sayisi, pek_tutari,
             sgk_isci_payi, sgk_isveren_payi, issizlik_isci_payi, issizlik_isveren_payi,
             hazine_indirimi_5510, net_odenecek_sgk, tahakkuk_fis_no, barkod, vade_tarihi)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id,
                donem_ay,
                donem_yil,
                sigortali_sayisi,
                pek_tutari,
                isci_sgk,
                isveren_sgk,
                isci_issiz,
                isveren_issiz,
                hazine_5510,
                net_sgk,
                fis_no,
                barkod,
                vade,
            ),
        )
        self.repo.conn.commit()
        return cur.lastrowid

    # ------------------------------------------------------------------
    # DİJİTAL VERGİ DAİRESİ (ivd.gib.gov.tr) METODLARI
    # ------------------------------------------------------------------
    def list_dijital_vd_tebligatlar(self, firma_id: int) -> list[dict[str, Any]]:
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            SELECT * FROM edonusum_dijital_vd_tebligat
            WHERE firma_id = ?
            ORDER BY id DESC
            """,
            (firma_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def tebligat_oku(self, tebligat_id: int) -> None:
        bugun = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            UPDATE edonusum_dijital_vd_tebligat
            SET durum = 'OKUNDU', okunma_tarihi = ?
            WHERE id = ?
            """,
            (bugun, tebligat_id),
        )
        self.repo.conn.commit()

    def list_dijital_vd_borclar(self, firma_id: int) -> list[dict[str, Any]]:
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            SELECT * FROM edonusum_dijital_vd_borclar
            WHERE firma_id = ?
            ORDER BY odendi ASC, vade_tarihi ASC
            """,
            (firma_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def borc_ode(self, borc_id: int) -> str:
        makbuz_no = f"GİB-MAK-{datetime.now().strftime('%Y%m%d')}-{random.randint(10000, 99999)}"
        bugun = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            UPDATE edonusum_dijital_vd_borclar
            SET odendi = 1, odeme_tarihi = ?, makbuz_no = ?
            WHERE id = ?
            """,
            (bugun, makbuz_no, borc_id),
        )
        self.repo.conn.commit()
        return makbuz_no

    # ------------------------------------------------------------------
    # GİB e-DEFTER PORTALI (edefter.gov.tr) METODLARI
    # ------------------------------------------------------------------
    def list_edefter_kayitlar(self, firma_id: int) -> list[dict[str, Any]]:
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            SELECT * FROM edonusum_edefter_kayitlar
            WHERE firma_id = ?
            ORDER BY donem_yil DESC, donem_ay DESC, defter_turu ASC
            """,
            (firma_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def olustur_edefter_berati(
        self,
        firma_id: int,
        donem_ay: int,
        donem_yil: int,
        defter_turu: str,
        toplam_borc: float,
        toplam_alacak: float,
        baslangic_madde: int = 1,
        bitis_madde: int = 100,
    ) -> int:
        raw_str = f"{firma_id}-{donem_yil}-{donem_ay}-{defter_turu}-{toplam_borc}-{toplam_alacak}"
        berat_hash = hashlib.sha256(raw_str.encode("utf-8")).hexdigest()
        xml_icerik = f"""<?xml version="1.0" encoding="UTF-8"?>
<edefter:berat xmlns:edefter="http://www.edefter.gov.tr">
  <firmaId>{firma_id}</firmaId>
  <donem>{donem_yil}-{donem_ay:02d}</donem>
  <tur>{defter_turu}</tur>
  <maddeAraligi>{baslangic_madde} - {bitis_madde}</maddeAraligi>
  <borc>{toplam_borc:.2f}</borc>
  <alacak>{toplam_alacak:.2f}</alacak>
  <ozet>{berat_hash}</ozet>
</edefter:berat>"""

        cur = self.repo.conn.cursor()
        cur.execute(
            """
            INSERT INTO edonusum_edefter_kayitlar
            (firma_id, donem_ay, donem_yil, defter_turu, yevmiye_madde_baslangic, yevmiye_madde_bitis,
             toplam_borc, toplam_alacak, berat_xml, berat_hash, durum)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'TASLAK')
            """,
            (
                firma_id,
                donem_ay,
                donem_yil,
                defter_turu,
                baslangic_madde,
                bitis_madde,
                toplam_borc,
                toplam_alacak,
                xml_icerik,
                berat_hash,
            ),
        )
        self.repo.conn.commit()
        return cur.lastrowid

    def imzala_edefter_berati(self, kayit_id: int) -> None:
        imza_tarihi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            UPDATE edonusum_edefter_kayitlar
            SET durum = 'IMZALANDI', mali_muhur_imza_tarihi = ?
            WHERE id = ?
            """,
            (imza_tarihi, kayit_id),
        )
        self.repo.conn.commit()

    def gib_onayla_edefter_berati(self, kayit_id: int) -> str:
        gib_hash = hashlib.sha256(f"GIB-APPROVED-{kayit_id}-{uuid.uuid4()}".encode("utf-8")).hexdigest()
        onay_tarihi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            UPDATE edonusum_edefter_kayitlar
            SET durum = 'GIB_ONAYLANDI', gib_onayli_berat_hash = ?, gib_onay_tarihi = ?
            WHERE id = ?
            """,
            (gib_hash, onay_tarihi, kayit_id),
        )
        self.repo.conn.commit()
        return gib_hash

    def list_edefter_bulut_yedekler(self, firma_id: int) -> list[dict[str, Any]]:
        """Firma için yedeklenmiş bulut e-defter arşivlerini listeler."""
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            SELECT * FROM edonusum_edefter_bulut_yedekler
            WHERE firma_id = ?
            ORDER BY donem_yil DESC, donem_ay DESC, versiyon_no DESC
            """,
            (firma_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def olustur_edefter_bulut_yedek(
        self,
        firma_id: int,
        donem_yil: int,
        donem_ay: int,
        yedekleme_turu: str = "BULUT_OTOMATIK",
        dosya_adi: str = "",
        boyut_kb: float = 0.0,
    ) -> dict[str, Any]:
        """Aynı dönem için önceki yedek varsa versiyon numarasını otomatik artırarak bulut yedek oluşturur."""
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            SELECT MAX(versiyon_no) FROM edonusum_edefter_bulut_yedekler
            WHERE firma_id = ? AND donem_yil = ? AND donem_ay = ?
            """,
            (firma_id, donem_yil, donem_ay),
        )
        row = cur.fetchone()
        max_ver = row[0] if (row and row[0] is not None) else 0
        yeni_versiyon = max_ver + 1

        if not dosya_adi:
            dosya_adi = f"eDefter_{donem_yil}_{donem_ay:02d}_v{yeni_versiyon}.zip"
        if boyut_kb <= 0.0:
            boyut_kb = round(random.uniform(1420.0, 3850.0), 2)

        raw_str = f"CLOUD-BACKUP-{firma_id}-{donem_yil}-{donem_ay}-v{yeni_versiyon}-{uuid.uuid4()}"
        sha256_hash = hashlib.sha256(raw_str.encode("utf-8")).hexdigest()
        yedek_zamani = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cur.execute(
            """
            INSERT INTO edonusum_edefter_bulut_yedekler
            (firma_id, donem_yil, donem_ay, versiyon_no, dosya_adi, yedekleme_turu, boyut_kb, sha256, durum, yedek_zamani)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'YEDEKLENDI', ?)
            """,
            (
                firma_id,
                donem_yil,
                donem_ay,
                yeni_versiyon,
                dosya_adi,
                yedekleme_turu,
                boyut_kb,
                sha256_hash,
                yedek_zamani,
            ),
        )
        self.repo.conn.commit()
        last_id = cur.lastrowid
        return {
            "id": last_id,
            "firma_id": firma_id,
            "donem_yil": donem_yil,
            "donem_ay": donem_ay,
            "versiyon_no": yeni_versiyon,
            "dosya_adi": dosya_adi,
            "yedekleme_turu": yedekleme_turu,
            "boyut_kb": boyut_kb,
            "sha256": sha256_hash,
            "durum": "YEDEKLENDI",
            "yedek_zamani": yedek_zamani,
        }

    # ------------------------------------------------------------------
    # GİB e-ARŞİV FATURA PORTALI METODLARI
    # ------------------------------------------------------------------
    def list_earsiv_faturalar(self, firma_id: int) -> list[dict[str, Any]]:
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            SELECT * FROM edonusum_earsiv_faturalar
            WHERE firma_id = ?
            ORDER BY id DESC
            """,
            (firma_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def olustur_earsiv_fatura(
        self,
        firma_id: int,
        alici_unvan: str,
        alici_vkn_tckn: str,
        matrah: float,
        kdv_orani: float = 20.0,
        fatura_turu: str = "SATIS",
        vergi_dairesi: str = "",
        fatura_tarihi: str | None = None,
    ) -> int:
        if not fatura_tarihi:
            fatura_tarihi = date.today().strftime("%Y-%m-%d")
        kdv_tutar = round(matrah * (kdv_orani / 100.0), 2)
        toplam = round(matrah + kdv_tutar, 2)
        fatura_no = f"GIB{datetime.now().strftime('%Y')}{random.randint(100000000, 999999999)}"
        ettn = str(uuid.uuid4())
        sms_kod = str(random.randint(100000, 999999))

        cur = self.repo.conn.cursor()
        cur.execute(
            """
            INSERT INTO edonusum_earsiv_faturalar
            (firma_id, fatura_no, ettn, fatura_tarihi, alici_unvan, alici_vkn_tckn, vergi_dairesi,
             fatura_turu, matrah, kdv_orani, kdv_tutar, toplam_tutar, durum, sms_dogrulama_kodu)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'TASLAK', ?)
            """,
            (
                firma_id,
                fatura_no,
                ettn,
                fatura_tarihi,
                alici_unvan,
                alici_vkn_tckn,
                vergi_dairesi,
                fatura_turu,
                matrah,
                kdv_orani,
                kdv_tutar,
                toplam,
                sms_kod,
            ),
        )
        self.repo.conn.commit()
        return cur.lastrowid

    def gib_imzala_earsiv_fatura(self, fatura_id: int) -> None:
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            UPDATE edonusum_earsiv_faturalar
            SET durum = 'GIB_IMZALANDI'
            WHERE id = ?
            """,
            (fatura_id,),
        )
        self.repo.conn.commit()

    # ------------------------------------------------------------------
    # DEFTER-BEYAN SİSTEMİ (DBS) METODLARI
    # ------------------------------------------------------------------
    def list_dbs_kayitlar(self, firma_id: int, kayit_turu: str | None = None) -> list[dict[str, Any]]:
        cur = self.repo.conn.cursor()
        if kayit_turu:
            cur.execute(
                """
                SELECT * FROM edonusum_dbs_kayitlar
                WHERE firma_id = ? AND kayit_turu = ?
                ORDER BY id DESC
                """,
                (firma_id, kayit_turu),
            )
        else:
            cur.execute(
                """
                SELECT * FROM edonusum_dbs_kayitlar
                WHERE firma_id = ?
                ORDER BY id DESC
                """,
                (firma_id,),
            )
        return [dict(r) for r in cur.fetchall()]

    def ekle_dbs_kayit(
        self,
        firma_id: int,
        kayit_turu: str,
        belge_turu: str,
        belge_tarihi: str,
        belge_no: str,
        aciklama: str,
        kdv_orani: float,
        tutar: float,
        stopaj_tutari: float = 0.0,
    ) -> int:
        kdv_tutari = round(tutar * (kdv_orani / 100.0), 2)
        toplam = round(tutar + kdv_tutari - stopaj_tutari, 2)
        cur = self.repo.conn.cursor()
        cur.execute(
            """
            INSERT INTO edonusum_dbs_kayitlar
            (firma_id, kayit_turu, belge_turu, belge_tarihi, belge_no, aciklama,
             kdv_orani, tutar, kdv_tutari, stopaj_tutari, toplam, gonderim_durumu)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'DBS_ONAYLI')
            """,
            (
                firma_id,
                kayit_turu,
                belge_turu,
                belge_tarihi,
                belge_no,
                aciklama,
                kdv_orani,
                tutar,
                kdv_tutari,
                stopaj_tutari,
                toplam,
            ),
        )
        self.repo.conn.commit()
        return cur.lastrowid

    def aktar_zirve_isletme_to_dbs(self, firma_id: int) -> int:
        """Zirve Pardus İşletme Defterindeki tüm kayıtları DBS sistemine aktarır."""
        isletme_kayitlari = self.repo.list_isletme_kayitlari(firma_id)
        aktarilan = 0
        cur = self.repo.conn.cursor()
        for r in isletme_kayitlari:
            turu = r.get("sayfa_turu", "GIDER")
            cur.execute(
                """
                INSERT INTO edonusum_dbs_kayitlar
                (firma_id, kayit_turu, belge_turu, belge_tarihi, belge_no, aciklama,
                 kdv_orani, tutar, kdv_tutari, toplam, gonderim_durumu)
                VALUES (?, ?, 'Fatura', ?, ?, ?, ?, ?, ?, ?, 'DBS_ONAYLI')
                """,
                (
                    firma_id,
                    turu,
                    r.get("kayit_tarihi", date.today().strftime("%Y-%m-%d")),
                    r.get("evrak_no", "EVR-1"),
                    r.get("aciklama", ""),
                    float(r.get("kdv_orani", 20.0)),
                    float(r.get("tutar", 0.0)),
                    float(r.get("kdv_tutari", 0.0)),
                    float(r.get("toplam_tutar", 0.0)),
                ),
            )
            aktarilan += 1
        self.repo.conn.commit()
        return aktarilan
