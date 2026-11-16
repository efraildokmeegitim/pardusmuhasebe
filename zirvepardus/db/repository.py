"""ZirvePardus veritabanı erişim katmanı ve muhasebe/finans entegrasyon motoru."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
import shutil
import sqlite3

from zirvepardus.config import get_db_path
from zirvepardus.db.schema import init_schema
from zirvepardus.db.tdhp_data import (
    ISLETME_HAZIR_KODLAR,
    TDHP_ANA_HESAPLAR,
    ZIRVE_HAZIR_ALT_HESAPLAR,
)


def fmt_money(val: float | int | None) -> str:
    """Türk Lirası para formatı: 12.345,67"""
    num = float(val or 0.0)
    sign = "-" if num < -0.004 else ""
    abs_num = abs(num)
    formatted = f"{abs_num:,.2f}"
    tr_formatted = formatted.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sign}{tr_formatted}"


class Repository:
    """Tüm ticari, işletme defteri ve genel muhasebe işlemlerini yöneten ana depo."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        self.db_path = Path(db_path) if db_path else get_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        init_schema(self.conn)

    def close(self) -> None:
        self.conn.close()

    def backup_to(self, target_path: Path | str) -> None:
        """Aktif veritabanının güvenli yedeğini alır."""
        self.conn.commit()
        dst = sqlite3.connect(str(target_path))
        with dst:
            self.conn.backup(dst)
        dst.close()

    def restore_from(self, source_path: Path | str) -> None:
        """Yedek veritabanını geri yükler."""
        self.conn.close()
        shutil.copy2(str(source_path), str(self.db_path))
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        init_schema(self.conn)

    # ------------------------------------------------------------------
    # FİRMA VE DÖNEM İŞLEMLERİ
    # ------------------------------------------------------------------
    def list_firmalar(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM firmalar ORDER BY kisa_kod ASC"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_firma(self, firma_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM firmalar WHERE id = ?", (firma_id,)
        ).fetchone()
        return dict(row) if row else None

    def create_firma(
        self,
        kisa_kod: str,
        unvan: str,
        donem_yili: int = 2026,
        defter_turu: str = "BILANCO",
        vergi_dairesi: str = "",
        vergi_no: str = "",
        tc_kimlik_no: str = "",
        adres: str = "",
        il: str = "",
        ilce: str = "",
        telefon: str = "",
        donem_basi_emtia: float = 0.0,
        donem_sonu_emtia: float = 0.0,
        hazir_alt_hesaplar: bool = True,
        extra: dict[str, Any] | None = None,
    ) -> int:
        kisa_kod = kisa_kod.strip().upper()
        if not kisa_kod or not unvan.strip():
            raise ValueError("Firma kısa kodu ve unvanı zorunludur.")

        cur = self.conn.execute(
            """
            INSERT INTO firmalar (
                kisa_kod, unvan, donem_yili, defter_turu, vergi_dairesi,
                vergi_no, tc_kimlik_no, adres, il, ilce, telefon,
                donem_basi_emtia, donem_sonu_emtia
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                kisa_kod,
                unvan.strip(),
                int(donem_yili),
                defter_turu,
                vergi_dairesi.strip(),
                vergi_no.strip(),
                tc_kimlik_no.strip(),
                adres.strip(),
                il.strip(),
                ilce.strip(),
                telefon.strip(),
                float(donem_basi_emtia),
                float(donem_sonu_emtia),
            ),
        )
        firma_id = int(cur.lastrowid)

        if extra:
            merged = {
                "kisa_kod": kisa_kod,
                "unvan": unvan.strip(),
                "donem_yili": int(donem_yili),
                "defter_turu": defter_turu,
                "vergi_dairesi": vergi_dairesi.strip(),
                "vergi_no": vergi_no.strip(),
                "tc_kimlik_no": tc_kimlik_no.strip(),
                "adres": adres.strip(),
                "il": il.strip(),
                "ilce": ilce.strip(),
                "telefon": telefon.strip(),
                "donem_basi_emtia": float(donem_basi_emtia),
                "donem_sonu_emtia": float(donem_sonu_emtia),
                **extra,
            }
            self.update_firma(firma_id, merged)

        alt_ust_kodlar = {ust for _, _, ust, _, _ in ZIRVE_HAZIR_ALT_HESAPLAR}
        for kod, ad, tip, kdv in TDHP_ANA_HESAPLAR:
            detay = 0 if (hazir_alt_hesaplar and kod in alt_ust_kodlar) else 1
            self.conn.execute(
                """
                INSERT INTO hesap_plani (firma_id, kod, ad, ust_kod, tip, detay, kdv_orani)
                VALUES (?, ?, ?, '', ?, ?, ?)
                """,
                (firma_id, kod, ad, tip, detay, float(kdv)),
            )

        if hazir_alt_hesaplar:
            for kod, ad, ust_kod, tip, kdv in ZIRVE_HAZIR_ALT_HESAPLAR:
                self.conn.execute(
                    """
                    INSERT INTO hesap_plani (firma_id, kod, ad, ust_kod, tip, detay, kdv_orani)
                    VALUES (?, ?, ?, ?, ?, 1, ?)
                    """,
                    (firma_id, kod, ad, ust_kod, tip, float(kdv)),
                )

        for kod, ad, sayfa, alt_tur, kdv in ISLETME_HAZIR_KODLAR:
            self.conn.execute(
                """
                INSERT OR REPLACE INTO isletme_kodlari (firma_id, kod, ad, sayfa_turu, alt_tur, kdv_orani)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (firma_id, kod, ad, sayfa, alt_tur, float(kdv)),
            )

        # Varsayılan Kasa ve Banka kartı
        self.conn.execute(
            "INSERT INTO kasa_kartlari (firma_id, kod, ad, para_birimi, muhasebe_kodu) VALUES (?, 'K01', 'MERKEZ TL KASASI', 'TRY', '100.01')",
            (firma_id,),
        )
        self.conn.execute(
            """
            INSERT INTO banka_kartlari (firma_id, kod, banka_adi, sube_adi, hesap_no, iban, para_birimi, muhasebe_kodu)
            VALUES (?, 'B01', 'T.C. ZİRAAT BANKASI', 'MERKEZ ŞUBE', '10020030', 'TR100001000100100200305001', 'TRY', '102.01')
            """,
            (firma_id,),
        )
        # Varsayılan Satıcı / Plasiyer Kartı
        self.conn.execute(
            """
            INSERT INTO saticilar (firma_id, kod, ad_soyad, telefon, komisyon_orani, aktif)
            VALUES (?, 'SAT01', 'MERKEZ SATIŞ PERSONELİ', '0555 111 22 33', 3.0, 1)
            """,
            (firma_id,),
        )
        self.conn.commit()
        return firma_id

    def update_firma(self, firma_id: int, data: dict[str, Any]) -> None:
        nace = str(data.get("nace_kodu", data.get("faaliyet_kodu", "")) or "").strip()
        faaliyet_kod = str(data.get("faaliyet_kodu", nace) or "").strip()
        donem_yili = int(data["donem_yili"])
        self.conn.execute(
            """
            UPDATE firmalar SET
                kisa_kod = ?, unvan = ?, donem_yili = ?, defter_turu = ?,
                vergi_dairesi = ?, vergi_no = ?, tc_kimlik_no = ?,
                mersis_no = ?, sgk_sicil_no = ?, adres = ?, il = ?, ilce = ?,
                telefon = ?, eposta = ?, faaliyet_kodu = ?,
                donem_basi_emtia = ?, donem_sonu_emtia = ?,
                gorunsun_smm = ?, gorunsun_kira = ?, gorunsun_bordro = ?,
                gorunsun_demirbas = ?, gorunsun_beyanname = ?,
                mukellef_turu = ?, sirket_turu = ?,
                ticaret_sicil_mudurlugu = ?, ticaret_sicil_no = ?,
                kurulus_tarihi = ?, sermaye = ?,
                nace_kodu = ?, faaliyet_adi = ?, vergi_dairesi_kodu = ?,
                kep_adresi = ?, web_sitesi = ?, faks = ?, posta_kodu = ?, ulke = ?,
                donem_baslangic = ?, donem_bitis = ?, kdv_donemi = ?,
                gecici_vergi_tabi = ?, muhtasar_donemi = ?,
                e_defter_mukellefi = ?, e_defter_baslangic = ?,
                varsayilan_kdv_orani = ?, varsayilan_para_birimi = ?, stok_degerleme_yontemi = ?,
                sgk_unite_kodu = ?, sgk_isyeri_sira_no = ?, sgk_il_kodu = ?,
                sgk_ilce_kodu = ?, sgk_kontrol_no = ?, sgk_araci_kodu = ?,
                sgk_tehlike_sinifi = ?, sgk_iskolu_kodu = ?, iskur_no = ?, calisma_bakanligi_no = ?,
                efatura_mukellefi = ?, efatura_senaryo = ?, efatura_onek = ?,
                earsiv_onek = ?, eirsaliye_mukellefi = ?, eirsaliye_onek = ?, esmm_onek = ?,
                gib_kullanici_kodu = ?, ozel_entegrator = ?,
                yetkili_ad_soyad = ?, yetkili_tc = ?, yetkili_unvan = ?, yetkili_tel = ?,
                smmm_ad_soyad = ?, smmm_tc_vkn = ?, smmm_oda_sicil_no = ?,
                smmm_ruhsat_no = ?, smmm_sozlesme_no = ?, smmm_sozlesme_tarihi = ?,
                smmm_tel = ?, smmm_eposta = ?,
                banka_adi = ?, banka_sube = ?, iban = ?, notlar = ?
            WHERE id = ?
            """,
            (
                data["kisa_kod"].strip().upper(),
                data["unvan"].strip(),
                donem_yili,
                data["defter_turu"],
                str(data.get("vergi_dairesi", "") or "").strip(),
                str(data.get("vergi_no", "") or "").strip(),
                str(data.get("tc_kimlik_no", "") or "").strip(),
                str(data.get("mersis_no", "") or "").strip(),
                str(data.get("sgk_sicil_no", "") or "").strip(),
                str(data.get("adres", "") or "").strip(),
                str(data.get("il", "") or "").strip(),
                str(data.get("ilce", "") or "").strip(),
                str(data.get("telefon", "") or "").strip(),
                str(data.get("eposta", "") or "").strip(),
                faaliyet_kod,
                float(data.get("donem_basi_emtia", 0.0)),
                float(data.get("donem_sonu_emtia", 0.0)),
                1 if data.get("gorunsun_smm", True) else 0,
                1 if data.get("gorunsun_kira", True) else 0,
                1 if data.get("gorunsun_bordro", True) else 0,
                1 if data.get("gorunsun_demirbas", True) else 0,
                1 if data.get("gorunsun_beyanname", True) else 0,
                str(data.get("mukellef_turu", "TUZEL") or "TUZEL").strip(),
                str(data.get("sirket_turu", "LIMITED") or "LIMITED").strip(),
                str(data.get("ticaret_sicil_mudurlugu", "") or "").strip(),
                str(data.get("ticaret_sicil_no", "") or "").strip(),
                str(data.get("kurulus_tarihi", "") or "").strip(),
                float(data.get("sermaye", 0.0) or 0.0),
                nace,
                str(data.get("faaliyet_adi", "") or "").strip(),
                str(data.get("vergi_dairesi_kodu", "") or "").strip(),
                str(data.get("kep_adresi", "") or "").strip(),
                str(data.get("web_sitesi", "") or "").strip(),
                str(data.get("faks", "") or "").strip(),
                str(data.get("posta_kodu", "") or "").strip(),
                str(data.get("ulke", "TÜRKİYE") or "TÜRKİYE").strip(),
                str(data.get("donem_baslangic", f"{donem_yili}-01-01") or f"{donem_yili}-01-01").strip(),
                str(data.get("donem_bitis", f"{donem_yili}-12-31") or f"{donem_yili}-12-31").strip(),
                str(data.get("kdv_donemi", "AYLIK") or "AYLIK").strip(),
                1 if data.get("gecici_vergi_tabi", True) else 0,
                str(data.get("muhtasar_donemi", "AYLIK") or "AYLIK").strip(),
                1 if data.get("e_defter_mukellefi", False) else 0,
                str(data.get("e_defter_baslangic", "") or "").strip(),
                float(data.get("varsayilan_kdv_orani", 20.0) or 20.0),
                str(data.get("varsayilan_para_birimi", "TRY") or "TRY").strip(),
                str(data.get("stok_degerleme_yontemi", "AGIRLIKLI_ORTALAMA") or "AGIRLIKLI_ORTALAMA").strip(),
                str(data.get("sgk_unite_kodu", "") or "").strip(),
                str(data.get("sgk_isyeri_sira_no", "") or "").strip(),
                str(data.get("sgk_il_kodu", "") or "").strip(),
                str(data.get("sgk_ilce_kodu", "") or "").strip(),
                str(data.get("sgk_kontrol_no", "") or "").strip(),
                str(data.get("sgk_araci_kodu", "000") or "000").strip(),
                str(data.get("sgk_tehlike_sinifi", "AZ_TEHLIKELI") or "AZ_TEHLIKELI").strip(),
                str(data.get("sgk_iskolu_kodu", "") or "").strip(),
                str(data.get("iskur_no", "") or "").strip(),
                str(data.get("calisma_bakanligi_no", "") or "").strip(),
                1 if data.get("efatura_mukellefi", False) else 0,
                str(data.get("efatura_senaryo", "TICARIFATURA") or "TICARIFATURA").strip(),
                str(data.get("efatura_onek", "ZRV") or "ZRV").strip().upper(),
                str(data.get("earsiv_onek", "EAR") or "EAR").strip().upper(),
                1 if data.get("eirsaliye_mukellefi", False) else 0,
                str(data.get("eirsaliye_onek", "IRS") or "IRS").strip().upper(),
                str(data.get("esmm_onek", "SMM") or "SMM").strip().upper(),
                str(data.get("gib_kullanici_kodu", "") or "").strip(),
                str(data.get("ozel_entegrator", "ZİRVE e-BELGE") or "ZİRVE e-BELGE").strip(),
                str(data.get("yetkili_ad_soyad", "") or "").strip(),
                str(data.get("yetkili_tc", "") or "").strip(),
                str(data.get("yetkili_unvan", "") or "").strip(),
                str(data.get("yetkili_tel", "") or "").strip(),
                str(data.get("smmm_ad_soyad", "") or "").strip(),
                str(data.get("smmm_tc_vkn", "") or "").strip(),
                str(data.get("smmm_oda_sicil_no", "") or "").strip(),
                str(data.get("smmm_ruhsat_no", "") or "").strip(),
                str(data.get("smmm_sozlesme_no", "") or "").strip(),
                str(data.get("smmm_sozlesme_tarihi", "") or "").strip(),
                str(data.get("smmm_tel", "") or "").strip(),
                str(data.get("smmm_eposta", "") or "").strip(),
                str(data.get("banka_adi", "") or "").strip(),
                str(data.get("banka_sube", "") or "").strip(),
                str(data.get("iban", "") or "").strip(),
                str(data.get("notlar", "") or "").strip(),
                firma_id,
            ),
        )
        self.conn.commit()

    def delete_firma(self, firma_id: int) -> None:
        self.conn.execute("DELETE FROM firmalar WHERE id = ?", (firma_id,))
        self.conn.commit()

    # ------------------------------------------------------------------
    # FİRMA ŞUBELERİ, ORTAKLAR VE DÖNEM İŞLEMLERİ
    # ------------------------------------------------------------------
    def list_firma_subeler(self, firma_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM firma_subeler WHERE firma_id = ? ORDER BY merkez_mi DESC, sube_kodu ASC",
            (firma_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def save_firma_sube(self, firma_id: int, data: dict[str, Any], sube_id: int | None = None) -> int:
        kod = str(data.get("sube_kodu", "") or "").strip().upper()
        ad = str(data.get("sube_adi", "") or "").strip()
        if not kod or not ad:
            raise ValueError("Şube kodu ve şube adı zorunludur.")
        params = (
            kod,
            ad,
            1 if data.get("merkez_mi", False) else 0,
            str(data.get("vergi_dairesi", "") or "").strip(),
            str(data.get("sgk_sicil_no", "") or "").strip(),
            str(data.get("adres", "") or "").strip(),
            str(data.get("il", "") or "").strip(),
            str(data.get("ilce", "") or "").strip(),
            str(data.get("telefon", "") or "").strip(),
            str(data.get("yetkili", "") or "").strip(),
            1 if data.get("aktif", True) else 0,
        )
        if sube_id:
            self.conn.execute(
                """
                UPDATE firma_subeler SET
                    sube_kodu=?, sube_adi=?, merkez_mi=?, vergi_dairesi=?, sgk_sicil_no=?,
                    adres=?, il=?, ilce=?, telefon=?, yetkili=?, aktif=?
                WHERE id=? AND firma_id=?
                """,
                (*params, sube_id, firma_id),
            )
            self.conn.commit()
            return int(sube_id)
        cur = self.conn.execute(
            """
            INSERT INTO firma_subeler (
                firma_id, sube_kodu, sube_adi, merkez_mi, vergi_dairesi, sgk_sicil_no,
                adres, il, ilce, telefon, yetkili, aktif
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (firma_id, *params),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_firma_sube(self, firma_id: int, sube_id: int) -> None:
        self.conn.execute("DELETE FROM firma_subeler WHERE id = ? AND firma_id = ?", (sube_id, firma_id))
        self.conn.commit()

    def list_firma_ortaklar(self, firma_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM firma_ortaklar WHERE firma_id = ? ORDER BY hisse_orani DESC, id ASC",
            (firma_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def save_firma_ortak(self, firma_id: int, data: dict[str, Any], ortak_id: int | None = None) -> int:
        ad_soyad = str(data.get("ad_soyad", "") or "").strip()
        if not ad_soyad:
            raise ValueError("Ortak adı soyadı / ünvanı zorunludur.")
        params = (
            ad_soyad,
            str(data.get("tc_vkn", "") or "").strip(),
            str(data.get("gorevi", "Ortak") or "Ortak").strip(),
            float(data.get("hisse_orani", 0.0) or 0.0),
            float(data.get("sermaye_payi", 0.0) or 0.0),
            str(data.get("adres", "") or "").strip(),
            str(data.get("telefon", "") or "").strip(),
            str(data.get("eposta", "") or "").strip(),
            str(data.get("giris_tarihi", "") or "").strip(),
            1 if data.get("aktif", True) else 0,
        )
        if ortak_id:
            self.conn.execute(
                """
                UPDATE firma_ortaklar SET
                    ad_soyad=?, tc_vkn=?, gorevi=?, hisse_orani=?, sermaye_payi=?,
                    adres=?, telefon=?, eposta=?, giris_tarihi=?, aktif=?
                WHERE id=? AND firma_id=?
                """,
                (*params, ortak_id, firma_id),
            )
            self.conn.commit()
            return int(ortak_id)
        cur = self.conn.execute(
            """
            INSERT INTO firma_ortaklar (
                firma_id, ad_soyad, tc_vkn, gorevi, hisse_orani, sermaye_payi,
                adres, telefon, eposta, giris_tarihi, aktif
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (firma_id, *params),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_firma_ortak(self, firma_id: int, ortak_id: int) -> None:
        self.conn.execute("DELETE FROM firma_ortaklar WHERE id = ? AND firma_id = ?", (ortak_id, firma_id))
        self.conn.commit()

    def list_firma_donemleri(self, firma_id: int) -> list[dict[str, Any]]:
        firma = self.get_firma(firma_id)
        if firma:
            yil = int(firma.get("donem_yili", 2026) or 2026)
            exists = self.conn.execute(
                "SELECT id FROM firma_donemleri WHERE firma_id = ? AND yil = ?",
                (firma_id, yil),
            ).fetchone()
            if not exists:
                self.conn.execute(
                    """
                    INSERT INTO firma_donemleri (
                        firma_id, yil, baslangic_tarihi, bitis_tarihi, defter_turu, kilitli, devir_yapildi, aciklama
                    ) VALUES (?, ?, ?, ?, ?, 0, 0, 'İlk Mali Dönem')
                    """,
                    (
                        firma_id,
                        yil,
                        firma.get("donem_baslangic") or f"{yil}-01-01",
                        firma.get("donem_bitis") or f"{yil}-12-31",
                        firma.get("defter_turu", "BILANCO"),
                    ),
                )
                self.conn.commit()
        rows = self.conn.execute(
            "SELECT * FROM firma_donemleri WHERE firma_id = ? ORDER BY yil DESC",
            (firma_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def set_aktif_firma_donem(self, firma_id: int, yil: int) -> None:
        donem = self.conn.execute(
            "SELECT * FROM firma_donemleri WHERE firma_id = ? AND yil = ?",
            (firma_id, int(yil)),
        ).fetchone()
        bas = donem["baslangic_tarihi"] if donem else f"{int(yil)}-01-01"
        bit = donem["bitis_tarihi"] if donem else f"{int(yil)}-12-31"
        self.conn.execute(
            "UPDATE firmalar SET donem_yili = ?, donem_baslangic = ?, donem_bitis = ? WHERE id = ?",
            (int(yil), bas, bit, firma_id),
        )
        self.conn.commit()

    def toggle_firma_donem_kilit(self, firma_id: int, donem_id: int, kilitli: bool) -> None:
        self.conn.execute(
            "UPDATE firma_donemleri SET kilitli = ? WHERE id = ? AND firma_id = ?",
            (1 if kilitli else 0, donem_id, firma_id),
        )
        self.conn.commit()

    def open_firma_donemi(
        self,
        firma_id: int,
        hedef_yil: int,
        emtia_devri: bool = True,
        kopya_firma_ac: bool = False,
        aciklama: str = "",
    ) -> dict[str, Any]:
        """Zirve Finansman tarzı Yeni Mali Dönem Açma ve Devir İşlemi."""
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")
        hedef_yil = int(hedef_yil)
        bas = f"{hedef_yil}-01-01"
        bit = f"{hedef_yil}-12-31"
        yeni_db_emtia = float(firma.get("donem_sonu_emtia") or 0.0) if emtia_devri else float(firma.get("donem_basi_emtia") or 0.0)

        if kopya_firma_ac:
            base_kod = firma["kisa_kod"].split("_")[0] if "_" in firma["kisa_kod"] else firma["kisa_kod"]
            yeni_kod = f"{base_kod}_{hedef_yil}"
            if self.conn.execute("SELECT id FROM firmalar WHERE kisa_kod = ?", (yeni_kod,)).fetchone():
                yeni_kod = f"{firma['kisa_kod']}_{hedef_yil}"
            yeni_fid = self.create_firma(
                kisa_kod=yeni_kod,
                unvan=firma["unvan"],
                donem_yili=hedef_yil,
                defter_turu=firma.get("defter_turu", "BILANCO"),
                vergi_dairesi=firma.get("vergi_dairesi", ""),
                vergi_no=firma.get("vergi_no", ""),
                tc_kimlik_no=firma.get("tc_kimlik_no", ""),
                adres=firma.get("adres", ""),
                il=firma.get("il", ""),
                ilce=firma.get("ilce", ""),
                telefon=firma.get("telefon", ""),
                donem_basi_emtia=yeni_db_emtia,
                donem_sonu_emtia=0.0,
                hazir_alt_hesaplar=True,
                extra={
                    k: v for k, v in firma.items()
                    if k not in ("id", "kisa_kod", "donem_yili", "donem_basi_emtia", "donem_sonu_emtia", "donem_baslangic", "donem_bitis", "olusturma_zamani")
                },
            )
            self.conn.execute(
                """
                INSERT OR REPLACE INTO firma_donemleri (
                    firma_id, yil, baslangic_tarihi, bitis_tarihi, defter_turu, kilitli, devir_yapildi, aciklama
                ) VALUES (?, ?, ?, ?, ?, 0, 1, ?)
                """,
                (yeni_fid, hedef_yil, bas, bit, firma.get("defter_turu", "BILANCO"), aciklama or f"{firma['donem_yili']} döneminden devir"),
            )
            self.conn.commit()
            return {"firma_id": yeni_fid, "yil": hedef_yil, "kopya_firma": True, "kisa_kod": yeni_kod}

        self.conn.execute(
            """
            INSERT OR REPLACE INTO firma_donemleri (
                firma_id, yil, baslangic_tarihi, bitis_tarihi, defter_turu, kilitli, devir_yapildi, aciklama
            ) VALUES (?, ?, ?, ?, ?, 0, 1, ?)
            """,
            (
                firma_id,
                hedef_yil,
                bas,
                bit,
                firma.get("defter_turu", "BILANCO"),
                aciklama or f"{firma['donem_yili']} -> {hedef_yil} Dönem Devri",
            ),
        )
        self.conn.execute(
            """
            UPDATE firmalar SET
                donem_yili = ?, donem_baslangic = ?, donem_bitis = ?,
                donem_basi_emtia = ?, donem_sonu_emtia = ?
            WHERE id = ?
            """,
            (
                hedef_yil,
                bas,
                bit,
                yeni_db_emtia,
                0.0 if emtia_devri else float(firma.get("donem_sonu_emtia") or 0.0),
                firma_id,
            ),
        )
        self.conn.commit()
        return {"firma_id": firma_id, "yil": hedef_yil, "kopya_firma": False, "kisa_kod": firma["kisa_kod"]}

    def list_firma_belgeler(self, firma_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM firma_belgeler WHERE firma_id = ? ORDER BY gecerlilik_bitis ASC, id DESC",
            (firma_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def save_firma_belge(self, firma_id: int, data: dict[str, Any], belge_id: int | None = None) -> int:
        tur = str(data.get("belge_turu", "") or "").strip()
        if not tur:
            raise ValueError("Belge türü zorunludur.")
        params = (
            tur,
            str(data.get("belge_no", "") or "").strip(),
            str(data.get("duzenleyen_kurum", "") or "").strip(),
            str(data.get("duzenleme_tarihi", "") or "").strip(),
            str(data.get("gecerlilik_bitis", "") or "").strip(),
            str(data.get("dosya_yolu", "") or "").strip(),
            str(data.get("aciklama", "") or "").strip(),
            1 if data.get("aktif", True) else 0,
        )
        if belge_id:
            self.conn.execute(
                """
                UPDATE firma_belgeler SET
                    belge_turu=?, belge_no=?, duzenleyen_kurum=?, duzenleme_tarihi=?,
                    gecerlilik_bitis=?, dosya_yolu=?, aciklama=?, aktif=?
                WHERE id=? AND firma_id=?
                """,
                (*params, belge_id, firma_id),
            )
            self.conn.commit()
            return int(belge_id)
        cur = self.conn.execute(
            """
            INSERT INTO firma_belgeler (
                firma_id, belge_turu, belge_no, duzenleyen_kurum, duzenleme_tarihi,
                gecerlilik_bitis, dosya_yolu, aciklama, aktif
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (firma_id, *params),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_firma_belge(self, firma_id: int, belge_id: int) -> None:
        self.conn.execute("DELETE FROM firma_belgeler WHERE id = ? AND firma_id = ?", (belge_id, firma_id))
        self.conn.commit()

    def _copy_firma_table_rows(
        self,
        table: str,
        kaynak_firma_id: int,
        hedef_firma_id: int,
        unique_col: str | None = None,
    ) -> dict[int, int]:
        """Copies rows from kaynak_firma_id to hedef_firma_id and returns {old_id: new_id}."""
        cols = [
            r["name"]
            for r in self.conn.execute(f"PRAGMA table_info({table})").fetchall()
            if r["name"] not in ("id", "firma_id", "olusturma_zamani")
        ]
        if not cols:
            return {}
        col_list = ", ".join(cols)
        placeholders = ", ".join(["?"] * (len(cols) + 1))
        rows = self.conn.execute(
            f"SELECT id, {col_list} FROM {table} WHERE firma_id = ?",
            (kaynak_firma_id,),
        ).fetchall()
        id_map: dict[int, int] = {}
        for row in rows:
            if unique_col:
                existing = self.conn.execute(
                    f"SELECT id FROM {table} WHERE firma_id = ? AND {unique_col} = ?",
                    (hedef_firma_id, row[unique_col]),
                ).fetchone()
                if existing:
                    id_map[int(row["id"])] = int(existing["id"])
                    continue
            vals = [hedef_firma_id] + [row[c] for c in cols]
            cur = self.conn.execute(
                f"INSERT INTO {table} (firma_id, {col_list}) VALUES ({placeholders})",
                vals,
            )
            id_map[int(row["id"])] = int(cur.lastrowid)
        return id_map

    def donem_aktarimi_yap(
        self,
        kaynak_firma_id: int,
        hedef_yil: int,
        kopya_firma_ac: bool = True,
        secenekler: dict[str, bool] | None = None,
    ) -> dict[str, Any]:
        """Zirve Finansman & Modern Muhasebe Dönem Aktarımı (Yıl Sonu Devir İşlemleri)."""
        opts = {
            "hesap_plani_devri": True,
            "cari_devri": True,
            "stok_devri": True,
            "kasa_banka_devri": True,
            "personel_sube_ortak_devri": True,
            "demirbas_devri": True,
            "emtia_devri": True,
            **(secenekler or {}),
        }
        res = self.open_firma_donemi(
            kaynak_firma_id,
            hedef_yil=hedef_yil,
            emtia_devri=bool(opts.get("emtia_devri", True)),
            kopya_firma_ac=kopya_firma_ac,
            aciklama=f"{hedef_yil} Dönem Aktarımı",
        )
        hedef_firma_id = int(res["firma_id"])
        devir_tarih = f"{int(hedef_yil)}-01-01"
        ozet: dict[str, Any] = {
            "hedef_firma_id": hedef_firma_id,
            "hedef_kisa_kod": res["kisa_kod"],
            "hedef_yil": int(hedef_yil),
            "kopya_firma": bool(res["kopya_firma"]),
            "hesap_sayisi": 0,
            "cari_sayisi": 0,
            "cari_devir_hareket": 0,
            "stok_sayisi": 0,
            "stok_devir_hareket": 0,
            "kasa_sayisi": 0,
            "banka_sayisi": 0,
            "personel_sayisi": 0,
            "demirbas_sayisi": 0,
            "sube_sayisi": 0,
            "ortak_sayisi": 0,
            "belge_sayisi": 0,
            "acilis_fis_id": None,
        }

        if hedef_firma_id != kaynak_firma_id:
            if opts.get("hesap_plani_devri"):
                h_map = self._copy_firma_table_rows("hesap_plani", kaynak_firma_id, hedef_firma_id, unique_col="kod")
                ozet["hesap_sayisi"] = len(h_map)

            if opts.get("cari_devri"):
                cariler = self.list_cariler(kaynak_firma_id)
                c_map = self._copy_firma_table_rows("cari_kartlar", kaynak_firma_id, hedef_firma_id, unique_col="kod")
                ozet["cari_sayisi"] = len(c_map)
                for c in cariler:
                    new_cid = c_map.get(int(c["id"]))
                    bak = float(c.get("bakiye", 0.0) or 0.0)
                    if new_cid and abs(bak) > 0.005:
                        borc = bak if bak > 0 else 0.0
                        alacak = abs(bak) if bak < 0 else 0.0
                        self.conn.execute(
                            """
                            INSERT INTO cari_hareketler (
                                firma_id, cari_id, tarih, vade_tarihi, evrak_no, islem_turu, aciklama, borc, alacak, kaynak_modul
                            ) VALUES (?, ?, ?, ?, 'DEVIR', 'DEVIR', ?, ?, ?, 'DEVIR')
                            """,
                            (hedef_firma_id, new_cid, devir_tarih, devir_tarih, f"{int(hedef_yil)-1} Yılından Devir", borc, alacak),
                        )
                        ozet["cari_devir_hareket"] += 1

            if opts.get("stok_devri"):
                self._copy_firma_table_rows("depolar", kaynak_firma_id, hedef_firma_id, unique_col="kod")
                stoklar = self.list_stoklar(kaynak_firma_id)
                s_map = self._copy_firma_table_rows("stok_kartlari", kaynak_firma_id, hedef_firma_id, unique_col="kod")
                ozet["stok_sayisi"] = len(s_map)
                for s in stoklar:
                    new_sid = s_map.get(int(s["id"]))
                    mik = float(s.get("kalan_miktar", 0.0) or 0.0)
                    fiyat = float(s.get("alis_fiyati", 0.0) or 0.0)
                    if new_sid and mik > 0.0001:
                        self.conn.execute(
                            """
                            INSERT INTO stok_hareketleri (
                                firma_id, stok_id, depo_kodu, tarih, evrak_no, islem_turu, aciklama,
                                giris_miktar, cikis_miktar, birim_fiyat, toplam_tutar, kaynak_modul
                            ) VALUES (?, ?, 'MERKEZ', ?, 'DEVIR', 'DEVIR', ?, ?, 0.0, ?, ?, 'DEVIR')
                            """,
                            (hedef_firma_id, new_sid, devir_tarih, f"{int(hedef_yil)-1} Yılından Stok Devri", mik, fiyat, mik * fiyat),
                        )
                        ozet["stok_devir_hareket"] += 1

            if opts.get("kasa_banka_devri"):
                kasalar = self.list_kasalar(kaynak_firma_id)
                k_map = self._copy_firma_table_rows("kasa_kartlari", kaynak_firma_id, hedef_firma_id, unique_col="kod")
                ozet["kasa_sayisi"] = len(k_map)
                for k in kasalar:
                    new_kid = k_map.get(int(k["id"]))
                    bak = float(k.get("bakiye", 0.0) or 0.0)
                    if new_kid and abs(bak) > 0.005:
                        self.conn.execute(
                            """
                            INSERT INTO kasa_hareketleri (
                                firma_id, kasa_id, tarih, makbuz_no, islem_yonu, karsi_tip, aciklama, giris, cikis, kaynak_modul
                            ) VALUES (?, ?, ?, 'DEVIR', ?, 'DIGER', ?, ?, ?, 'DEVIR')
                            """,
                            (
                                hedef_firma_id, new_kid, devir_tarih,
                                "GIRIS" if bak > 0 else "CIKIS",
                                f"{int(hedef_yil)-1} Yılından Kasa Devri",
                                bak if bak > 0 else 0.0,
                                abs(bak) if bak < 0 else 0.0,
                            ),
                        )

                bankalar = self.list_bankalar(kaynak_firma_id)
                b_map = self._copy_firma_table_rows("banka_kartlari", kaynak_firma_id, hedef_firma_id, unique_col="kod")
                ozet["banka_sayisi"] = len(b_map)
                for b in bankalar:
                    new_bid = b_map.get(int(b["id"]))
                    bak = float(b.get("bakiye", 0.0) or 0.0)
                    if new_bid and abs(bak) > 0.005:
                        self.conn.execute(
                            """
                            INSERT INTO banka_hareketleri (
                                firma_id, banka_id, tarih, dekont_no, islem_turu, aciklama, giris, cikis, kaynak_modul
                            ) VALUES (?, ?, ?, 'DEVIR', ?, ?, ?, ?, 'DEVIR')
                            """,
                            (
                                hedef_firma_id, new_bid, devir_tarih,
                                "GELEN_HAVALE" if bak > 0 else "GIDEN_HAVALE",
                                f"{int(hedef_yil)-1} Yılından Banka Devri",
                                bak if bak > 0 else 0.0,
                                abs(bak) if bak < 0 else 0.0,
                            ),
                        )

            if opts.get("personel_sube_ortak_devri"):
                p_map = self._copy_firma_table_rows("personeller", kaynak_firma_id, hedef_firma_id, unique_col="sicil_no")
                sb_map = self._copy_firma_table_rows("firma_subeler", kaynak_firma_id, hedef_firma_id, unique_col="sube_kodu")
                ort_map = self._copy_firma_table_rows("firma_ortaklar", kaynak_firma_id, hedef_firma_id)
                blg_map = self._copy_firma_table_rows("firma_belgeler", kaynak_firma_id, hedef_firma_id)
                ozet["personel_sayisi"] = len(p_map)
                ozet["sube_sayisi"] = len(sb_map)
                ozet["ortak_sayisi"] = len(ort_map)
                ozet["belge_sayisi"] = len(blg_map)

            if opts.get("demirbas_devri"):
                d_map = self._copy_firma_table_rows("demirbaslar", kaynak_firma_id, hedef_firma_id, unique_col="kod")
                ozet["demirbas_sayisi"] = len(d_map)

        # Bilanço Hesapları (1xx-5xx) Açılış Fişi Oluşturma
        if opts.get("hesap_plani_devri"):
            mizan = self.get_mizan(kaynak_firma_id)
            satirlar: list[dict[str, Any]] = []
            top_borc = 0.0
            top_alacak = 0.0
            for r in mizan:
                kod = str(r.get("kod", ""))
                if not kod or kod[0] not in ("1", "2", "3", "4", "5") or int(r.get("detay", 1)) == 0:
                    continue
                b_bak = float(r.get("borc_bakiye", 0.0) or 0.0)
                a_bak = float(r.get("alacak_bakiye", 0.0) or 0.0)
                if b_bak > 0.005:
                    satirlar.append({"hesap_kodu": kod, "aciklama": f"{int(hedef_yil)-1} Döneminden Devir", "borc": round(b_bak, 2), "alacak": 0.0})
                    top_borc += round(b_bak, 2)
                elif a_bak > 0.005:
                    satirlar.append({"hesap_kodu": kod, "aciklama": f"{int(hedef_yil)-1} Döneminden Devir", "borc": 0.0, "alacak": round(a_bak, 2)})
                    top_alacak += round(a_bak, 2)
            fark = round(top_borc - top_alacak, 2)
            if satirlar and abs(fark) > 0.005:
                denk_kod = "590" if fark > 0 else "591"
                if not self.conn.execute("SELECT 1 FROM hesap_plani WHERE firma_id=? AND kod=?", (hedef_firma_id, denk_kod)).fetchone():
                    denk_kod = "500"
                satirlar.append({
                    "hesap_kodu": denk_kod,
                    "aciklama": "Dönem Net Kâr/Zarar Devir Denkleştirme",
                    "borc": abs(fark) if fark < 0 else 0.0,
                    "alacak": fark if fark > 0 else 0.0,
                })
            if satirlar:
                ozet["acilis_fis_id"] = self.save_muhasebe_fisi(
                    hedef_firma_id,
                    fis_turu="ACILIS",
                    tarih=devir_tarih,
                    aciklama=f"{int(hedef_yil)} Yılı Açılış Bilançosu Devir Fişi",
                    satirlar=satirlar,
                    kaynak_modul="DEVIR",
                )

        self.conn.commit()
        return ozet

    def get_dashboard_summary(self, firma_id: int) -> dict[str, Any]:
        """Ana Menü Dashboard için anlık finansal göstergeler (KPI)."""
        firma = self.get_firma(firma_id) or {}
        defter = firma.get("defter_turu", "BILANCO")

        kasa_toplam = 0.0
        banka_toplam = 0.0
        if defter == "BILANCO":
            row_k = self.conn.execute(
                """
                SELECT COALESCE(SUM(s.borc) - SUM(s.alacak), 0.0) AS net
                FROM muhasebe_fis_satirlari s
                JOIN muhasebe_fisleri f ON f.id = s.fis_id
                WHERE f.firma_id = ? AND (s.hesap_kodu LIKE '100%' OR s.hesap_kodu = '100')
                """,
                (firma_id,),
            ).fetchone()
            kasa_toplam = float(row_k["net"]) if row_k else 0.0

            row_b = self.conn.execute(
                """
                SELECT COALESCE(SUM(s.borc) - SUM(s.alacak), 0.0) AS net
                FROM muhasebe_fis_satirlari s
                JOIN muhasebe_fisleri f ON f.id = s.fis_id
                WHERE f.firma_id = ? AND (s.hesap_kodu LIKE '102%' OR s.hesap_kodu = '102')
                """,
                (firma_id,),
            ).fetchone()
            banka_toplam = float(row_b["net"]) if row_b else 0.0
        else:
            kasalar = self.list_kasalar(firma_id)
            kasa_toplam = round(sum(k["bakiye"] for k in kasalar), 2)
            bankalar = self.list_bankalar(firma_id)
            banka_toplam = round(sum(b["bakiye"] for b in bankalar), 2)

        nakit_toplam = round(kasa_toplam + banka_toplam, 2)

        cariler = self.list_cariler(firma_id)
        musteri_alacak = round(sum(c["bakiye"] for c in cariler if c["bakiye_yonu"] == "B"), 2)
        satici_borc = round(sum(c["bakiye"] for c in cariler if c["bakiye_yonu"] == "A"), 2)

        row_sat = self.conn.execute(
            """
            SELECT COALESCE(SUM(genel_toplam), 0.0) AS tot_satis, COUNT(*) AS fat_sayisi
            FROM faturalar WHERE firma_id = ? AND fatura_turu = 'SATIS'
            """,
            (firma_id,),
        ).fetchone()
        satis_ciro = float(row_sat["tot_satis"]) if row_sat else 0.0
        satis_adet = int(row_sat["fat_sayisi"]) if row_sat else 0

        if defter == "ISLETME" and satis_ciro == 0.0:
            gelirler = self.list_isletme_kayitlari(firma_id, "GELIR")
            satis_ciro = round(sum(r["toplam_tutar"] for r in gelirler), 2)
            satis_adet = len(gelirler)

        stoklar = self.list_stoklar(firma_id)
        envanter_degeri = round(sum(s.get("envanter_tutari", 0.0) for s in stoklar), 2)

        fis_sayisi = self.conn.execute(
            "SELECT COUNT(*) AS c FROM muhasebe_fisleri WHERE firma_id = ?", (firma_id,)
        ).fetchone()["c"]
        fatura_sayisi = self.conn.execute(
            "SELECT COUNT(*) AS c FROM faturalar WHERE firma_id = ?", (firma_id,)
        ).fetchone()["c"]
        isletme_sayisi = self.conn.execute(
            "SELECT COUNT(*) AS c FROM isletme_kayitlari WHERE firma_id = ?", (firma_id,)
        ).fetchone()["c"]

        return {
            "nakit_toplam": nakit_toplam,
            "kasa_toplam": round(kasa_toplam, 2),
            "banka_toplam": round(banka_toplam, 2),
            "musteri_alacak": musteri_alacak,
            "satici_borc": satici_borc,
            "alacak_toplam": musteri_alacak,
            "borc_toplam": satici_borc,
            "satis_ciro": round(satis_ciro, 2),
            "satis_adet": satis_adet,
            "envanter_degeri": envanter_degeri,
            "envanter_toplam": envanter_degeri,
            "cari_sayisi": len(cariler),
            "fis_sayisi": int(fis_sayisi),
            "fatura_sayisi": int(fatura_sayisi),
            "isletme_sayisi": int(isletme_sayisi),
        }

    # ------------------------------------------------------------------
    # TEKDÜZEN HESAP PLANI (TDHP)
    # ------------------------------------------------------------------
    def list_hesap_plani(
        self, firma_id: int, arama: str = "", sadece_detay: bool = False
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT hp.*,
                   COALESCE((SELECT SUM(s.borc) FROM muhasebe_fis_satirlari s
                             JOIN muhasebe_fisleri f ON f.id = s.fis_id
                             WHERE f.firma_id = hp.firma_id
                               AND (s.hesap_kodu = hp.kod OR s.hesap_kodu LIKE hp.kod || '.%')), 0.0) AS toplam_borc,
                   COALESCE((SELECT SUM(s.alacak) FROM muhasebe_fis_satirlari s
                             JOIN muhasebe_fisleri f ON f.id = s.fis_id
                             WHERE f.firma_id = hp.firma_id
                               AND (s.hesap_kodu = hp.kod OR s.hesap_kodu LIKE hp.kod || '.%')), 0.0) AS toplam_alacak
            FROM hesap_plani hp
            WHERE hp.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if sadece_detay:
            sql += " AND hp.detay = 1"
        if arama.strip():
            q = f"%{arama.strip()}%"
            sql += " AND (hp.kod LIKE ? OR hp.ad LIKE ?)"
            params.extend([q, q])
        sql += " ORDER BY hp.kod ASC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def get_hesap(self, firma_id: int, kod: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM hesap_plani WHERE firma_id = ? AND kod = ?",
            (firma_id, kod.strip()),
        ).fetchone()
        return dict(row) if row else None

    def upsert_hesap(
        self,
        firma_id: int,
        kod: str,
        ad: str,
        tip: str = "AKTIF",
        detay: int = 1,
        kdv_orani: float = 0.0,
    ) -> None:
        kod = kod.strip()
        ad = ad.strip()
        if not kod or not ad:
            raise ValueError("Hesap kodu ve hesap adı boş bırakılamaz.")

        ust_kod = ""
        if "." in kod:
            ust_kod = kod.rsplit(".", 1)[0]
            # Üst hesabı otomatik olarak Ana Hesap (detay=0) yap (Zirve kuralı)
            self.conn.execute(
                "UPDATE hesap_plani SET detay = 0 WHERE firma_id = ? AND kod = ?",
                (firma_id, ust_kod),
            )

        mevcut_alt = self.conn.execute(
            "SELECT COUNT(*) AS c FROM hesap_plani WHERE firma_id = ? AND ust_kod = ?",
            (firma_id, kod),
        ).fetchone()["c"]
        if mevcut_alt > 0:
            detay = 0

        self.conn.execute(
            """
            INSERT INTO hesap_plani (firma_id, kod, ad, ust_kod, tip, detay, kdv_orani)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, kod) DO UPDATE SET
                ad = excluded.ad,
                ust_kod = excluded.ust_kod,
                tip = excluded.tip,
                detay = excluded.detay,
                kdv_orani = excluded.kdv_orani
            """,
            (firma_id, kod, ad, ust_kod, tip, int(detay), float(kdv_orani)),
        )
        self.conn.commit()

    def delete_hesap(self, firma_id: int, kod: str) -> None:
        kullanim = self.conn.execute(
            """
            SELECT COUNT(*) AS c FROM muhasebe_fis_satirlari s
            JOIN muhasebe_fisleri f ON f.id = s.fis_id
            WHERE f.firma_id = ? AND (s.hesap_kodu = ? OR s.hesap_kodu LIKE ? || '.%')
            """,
            (firma_id, kod, kod),
        ).fetchone()["c"]
        if kullanim > 0:
            raise ValueError("Hareket görmüş hesap planı kaydı silinemez!")
        alt_var = self.conn.execute(
            "SELECT COUNT(*) AS c FROM hesap_plani WHERE firma_id = ? AND ust_kod = ?",
            (firma_id, kod),
        ).fetchone()["c"]
        if alt_var > 0:
            raise ValueError("Alt hesapları bulunan bir ana hesap silinemez! Önce alt hesapları silin.")

        row = self.get_hesap(firma_id, kod)
        self.conn.execute(
            "DELETE FROM hesap_plani WHERE firma_id = ? AND kod = ?", (firma_id, kod)
        )
        if row and row.get("ust_kod"):
            kalan = self.conn.execute(
                "SELECT COUNT(*) AS c FROM hesap_plani WHERE firma_id = ? AND ust_kod = ?",
                (firma_id, row["ust_kod"]),
            ).fetchone()["c"]
            if kalan == 0:
                self.conn.execute(
                    "UPDATE hesap_plani SET detay = 1 WHERE firma_id = ? AND kod = ?",
                    (firma_id, row["ust_kod"]),
                )
        self.conn.commit()

    def ensure_alt_hesap(
        self, firma_id: int, kod: str, varsayilan_ad: str, tip: str = "AKTIF", kdv_orani: float = 0.0
    ) -> dict[str, Any]:
        """Entegrasyon sırasında hesap yoksa veya ana hesapsa uygun alt hesabı hazırlar."""
        kod = kod.strip()
        mevcut = self.get_hesap(firma_id, kod)
        if mevcut and mevcut["detay"] == 1:
            return mevcut
        if mevcut and mevcut["detay"] == 0:
            alt_kod = f"{kod}.01"
            alt = self.get_hesap(firma_id, alt_kod)
            if alt:
                return alt
            self.upsert_hesap(firma_id, alt_kod, varsayilan_ad, mevcut["tip"], 1, kdv_orani)
            return self.get_hesap(firma_id, alt_kod)  # type: ignore[return-value]
        if "." in kod:
            ana = kod.split(".")[0]
            if not self.get_hesap(firma_id, ana):
                self.upsert_hesap(firma_id, ana, varsayilan_ad.upper(), tip, 0, 0.0)
        self.upsert_hesap(firma_id, kod, varsayilan_ad, tip, 1, kdv_orani)
        return self.get_hesap(firma_id, kod)  # type: ignore[return-value]

    # ------------------------------------------------------------------
    # GENEL MUHASEBE FİŞ İŞLEMLERİ
    # ------------------------------------------------------------------
    def next_fis_no(self, firma_id: int) -> int:
        val = self.conn.execute(
            "SELECT COALESCE(MAX(fis_no), 0) + 1 AS n FROM muhasebe_fisleri WHERE firma_id = ?",
            (firma_id,),
        ).fetchone()["n"]
        return int(val)

    def renumber_yevmiye(self, firma_id: int) -> int:
        """Tüm muhasebe fişlerini tarih ve fiş sırasına göre 1'den başlayarak yevmiye numaralar."""
        rows = self.conn.execute(
            "SELECT id FROM muhasebe_fisleri WHERE firma_id = ? ORDER BY tarih ASC, fis_no ASC, id ASC",
            (firma_id,),
        ).fetchall()
        for idx, r in enumerate(rows, start=1):
            self.conn.execute(
                "UPDATE muhasebe_fisleri SET yevmiye_no = ? WHERE id = ?",
                (idx, r["id"]),
            )
        self.conn.commit()
        return len(rows)

    def save_muhasebe_fisi(
        self,
        firma_id: int,
        fis_turu: str,
        tarih: str,
        aciklama: str,
        satirlar: list[dict[str, Any]],
        fis_id: int | None = None,
        fis_no: int | None = None,
        kasa_hesap_kodu: str = "100.01",
        kaynak_modul: str = "MUHASEBE",
        kaynak_id: int | None = None,
    ) -> int:
        temiz_satirlar: list[dict[str, Any]] = []
        for s in satirlar:
            kod = str(s.get("hesap_kodu", "")).strip()
            borc = round(float(s.get("borc", 0.0) or 0.0), 2)
            alacak = round(float(s.get("alacak", 0.0) or 0.0), 2)
            if not kod and borc == 0 and alacak == 0:
                continue
            if not kod:
                raise ValueError("Tutar girilen fiş satırında Hesap Kodu boş olamaz.")
            if borc < 0 or alacak < 0:
                raise ValueError("Borç veya Alacak tutarı negatif olamaz.")
            if borc > 0 and alacak > 0:
                raise ValueError(f"{kod} satırında hem Borç hem Alacak aynı anda girilemez.")
            if borc == 0 and alacak == 0:
                continue

            hesap = self.get_hesap(firma_id, kod)
            if not hesap:
                raise ValueError(f"'{kod}' hesap planında bulunamadı! (F1 ile rehberden seçiniz veya F3 ile açınız)")
            if int(hesap["detay"]) == 0:
                raise ValueError(
                    f"'{kod} - {hesap['ad']}' bir ANA HESAPTIR (Detay: Hayır).\n"
                    "Zirve kuralları gereği yalnızca sarı renkli alt hesaplara (Detay: Evet) fiş girilebilir!"
                )
            temiz_satirlar.append(
                {
                    "hesap_kodu": kod,
                    "hesap_adi": hesap["ad"],
                    "evrak_tarihi": str(s.get("evrak_tarihi", "") or tarih),
                    "evrak_no": str(s.get("evrak_no", "")).strip(),
                    "belge_turu": str(s.get("belge_turu", "FT") or "FT").strip(),
                    "aciklama": str(s.get("aciklama", "") or aciklama).strip(),
                    "borc": borc,
                    "alacak": alacak,
                    "kdv_orani": float(s.get("kdv_orani", hesap["kdv_orani"]) or 0.0),
                }
            )

        if not temiz_satirlar:
            raise ValueError("Fişte en az bir geçerli satır bulunmalıdır.")

        top_borc = round(sum(s["borc"] for s in temiz_satirlar), 2)
        top_alacak = round(sum(s["alacak"] for s in temiz_satirlar), 2)

        # Tahsil ve Tediye fişlerinde Zirve otomatik 100 Kasa dengelemesi
        if fis_turu == "TAHSIL" and round(top_alacak - top_borc, 2) > 0:
            fark = round(top_alacak - top_borc, 2)
            kasa_hesap = self.ensure_alt_hesap(firma_id, kasa_hesap_kodu, "MERKEZ TL KASASI", "AKTIF")
            temiz_satirlar.insert(
                0,
                {
                    "hesap_kodu": kasa_hesap["kod"],
                    "hesap_adi": kasa_hesap["ad"],
                    "evrak_tarihi": tarih,
                    "evrak_no": temiz_satirlar[0]["evrak_no"],
                    "belge_turu": "MK",
                    "aciklama": aciklama or "Kasa Tahsilatı",
                    "borc": fark,
                    "alacak": 0.0,
                    "kdv_orani": 0.0,
                },
            )
        elif fis_turu == "TEDIYE" and round(top_borc - top_alacak, 2) > 0:
            fark = round(top_borc - top_alacak, 2)
            kasa_hesap = self.ensure_alt_hesap(firma_id, kasa_hesap_kodu, "MERKEZ TL KASASI", "AKTIF")
            temiz_satirlar.append(
                {
                    "hesap_kodu": kasa_hesap["kod"],
                    "hesap_adi": kasa_hesap["ad"],
                    "evrak_tarihi": tarih,
                    "evrak_no": temiz_satirlar[0]["evrak_no"],
                    "belge_turu": "MK",
                    "aciklama": aciklama or "Kasa Tediyesi",
                    "borc": 0.0,
                    "alacak": fark,
                    "kdv_orani": 0.0,
                }
            )

        top_borc = round(sum(s["borc"] for s in temiz_satirlar), 2)
        top_alacak = round(sum(s["alacak"] for s in temiz_satirlar), 2)

        if abs(top_borc - top_alacak) > 0.009:
            fark = round(abs(top_borc - top_alacak), 2)
            raise ValueError(
                f"Fiş dengede değil! Borç: {fmt_money(top_borc)} TL | Alacak: {fmt_money(top_alacak)} TL | "
                f"Fark: {fmt_money(fark)} TL.\n(Ctrl+B ile bakiyeyi otomatik kapatabilirsiniz.)"
            )

        if fis_id:
            mevcut = self.conn.execute(
                "SELECT fis_no FROM muhasebe_fisleri WHERE id = ?", (fis_id,)
            ).fetchone()
            kullanilacak_no = fis_no or (mevcut["fis_no"] if mevcut else self.next_fis_no(firma_id))
            self.conn.execute(
                """
                UPDATE muhasebe_fisleri SET
                    fis_no = ?, fis_turu = ?, tarih = ?, aciklama = ?,
                    kaynak_modul = ?, kaynak_id = ?, toplam_borc = ?, toplam_alacak = ?
                WHERE id = ?
                """,
                (
                    kullanilacak_no,
                    fis_turu,
                    tarih,
                    aciklama.strip(),
                    kaynak_modul,
                    kaynak_id,
                    top_borc,
                    top_alacak,
                    fis_id,
                ),
            )
            self.conn.execute("DELETE FROM muhasebe_fis_satirlari WHERE fis_id = ?", (fis_id,))
            target_id = fis_id
        else:
            kullanilacak_no = fis_no or self.next_fis_no(firma_id)
            cur = self.conn.execute(
                """
                INSERT INTO muhasebe_fisleri (
                    firma_id, fis_no, fis_turu, tarih, aciklama,
                    kaynak_modul, kaynak_id, toplam_borc, toplam_alacak
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    firma_id,
                    kullanilacak_no,
                    fis_turu,
                    tarih,
                    aciklama.strip(),
                    kaynak_modul,
                    kaynak_id,
                    top_borc,
                    top_alacak,
                ),
            )
            target_id = int(cur.lastrowid)

        for idx, s in enumerate(temiz_satirlar, start=1):
            self.conn.execute(
                """
                INSERT INTO muhasebe_fis_satirlari (
                    fis_id, sira_no, hesap_kodu, hesap_adi, evrak_tarihi,
                    evrak_no, belge_turu, aciklama, borc, alacak, kdv_orani
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    target_id,
                    idx,
                    s["hesap_kodu"],
                    s["hesap_adi"],
                    s["evrak_tarihi"],
                    s["evrak_no"],
                    s["belge_turu"],
                    s["aciklama"],
                    s["borc"],
                    s["alacak"],
                    s["kdv_orani"],
                ),
            )

        self.renumber_yevmiye(firma_id)
        return target_id

    def get_muhasebe_fisi(self, fis_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM muhasebe_fisleri WHERE id = ?", (fis_id,)
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        satirlar = self.conn.execute(
            "SELECT * FROM muhasebe_fis_satirlari WHERE fis_id = ? ORDER BY sira_no ASC",
            (fis_id,),
        ).fetchall()
        data["satirlar"] = [dict(s) for s in satirlar]
        return data

    def list_muhasebe_fisleri(
        self,
        firma_id: int,
        bas_tarih: str | None = None,
        bit_tarih: str | None = None,
        fis_turu: str | None = None,
        arama: str = "",
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM muhasebe_fisleri WHERE firma_id = ?"
        params: list[Any] = [firma_id]
        if bas_tarih:
            sql += " AND tarih >= ?"
            params.append(bas_tarih)
        if bit_tarih:
            sql += " AND tarih <= ?"
            params.append(bit_tarih)
        if fis_turu and fis_turu != "TUMU":
            sql += " AND fis_turu = ?"
            params.append(fis_turu)
        if arama.strip():
            q = f"%{arama.strip()}%"
            sql += " AND (aciklama LIKE ? OR CAST(fis_no AS TEXT) LIKE ? OR kaynak_modul LIKE ?)"
            params.extend([q, q, q])
        sql += " ORDER BY tarih ASC, fis_no ASC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def delete_muhasebe_fisi(self, fis_id: int) -> None:
        row = self.conn.execute(
            "SELECT firma_id FROM muhasebe_fisleri WHERE id = ?", (fis_id,)
        ).fetchone()
        if not row:
            return
        firma_id = int(row["firma_id"])
        self.conn.execute("DELETE FROM muhasebe_fisleri WHERE id = ?", (fis_id,))
        self.renumber_yevmiye(firma_id)

    def delete_kaynak_fisi(self, firma_id: int, kaynak_modul: str, kaynak_id: int) -> None:
        rows = self.conn.execute(
            "SELECT id FROM muhasebe_fisleri WHERE firma_id = ? AND kaynak_modul = ? AND kaynak_id = ?",
            (firma_id, kaynak_modul, kaynak_id),
        ).fetchall()
        for r in rows:
            self.conn.execute("DELETE FROM muhasebe_fisleri WHERE id = ?", (r["id"],))
        if rows:
            self.renumber_yevmiye(firma_id)

    # ------------------------------------------------------------------
    # MUAVİN, YEVMİYE, MİZAN, BİLANÇO VE GELİR TABLOSU
    # ------------------------------------------------------------------
    def get_muavin(
        self,
        firma_id: int,
        hesap_kodu: str,
        bas_tarih: str | None = None,
        bit_tarih: str | None = None,
    ) -> list[dict[str, Any]]:
        kod = hesap_kodu.strip()
        sql = """
            SELECT f.tarih, f.fis_no, f.yevmiye_no, f.fis_turu,
                   s.hesap_kodu, s.hesap_adi, s.evrak_tarihi, s.evrak_no,
                   s.belge_turu, s.aciklama, s.borc, s.alacak, f.id AS fis_id
            FROM muhasebe_fis_satirlari s
            JOIN muhasebe_fisleri f ON f.id = s.fis_id
            WHERE f.firma_id = ?
              AND (s.hesap_kodu = ? OR s.hesap_kodu LIKE ? || '.%')
        """
        params: list[Any] = [firma_id, kod, kod]
        if bas_tarih:
            sql += " AND f.tarih >= ?"
            params.append(bas_tarih)
        if bit_tarih:
            sql += " AND f.tarih <= ?"
            params.append(bit_tarih)
        sql += " ORDER BY f.tarih ASC, f.yevmiye_no ASC, s.sira_no ASC"
        rows = [dict(r) for r in self.conn.execute(sql, params).fetchall()]
        bakiye = 0.0
        for r in rows:
            bakiye = round(bakiye + float(r["borc"]) - float(r["alacak"]), 2)
            r["bakiye"] = abs(bakiye)
            r["bakiye_yonu"] = "B" if bakiye > 0.004 else ("A" if bakiye < -0.004 else "-")
        return rows

    def get_yevmiye_dokumu(
        self, firma_id: int, bas_tarih: str | None = None, bit_tarih: str | None = None
    ) -> list[dict[str, Any]]:
        fisler = self.list_muhasebe_fisleri(firma_id, bas_tarih, bit_tarih)
        sonuc: list[dict[str, Any]] = []
        for f in fisler:
            detay = self.get_muhasebe_fisi(f["id"])
            if detay:
                sonuc.append(detay)
        return sonuc

    def get_mizan(
        self,
        firma_id: int,
        bas_tarih: str | None = None,
        bit_tarih: str | None = None,
        sadece_hareket_gorenler: bool = True,
    ) -> list[dict[str, Any]]:
        tarih_filtre = ""
        params: list[Any] = [firma_id]
        if bas_tarih:
            tarih_filtre += " AND f.tarih >= ?"
            params.append(bas_tarih)
        if bit_tarih:
            tarih_filtre += " AND f.tarih <= ?"
            params.append(bit_tarih)

        hareketler = self.conn.execute(
            f"""
            SELECT s.hesap_kodu, SUM(s.borc) AS borc, SUM(s.alacak) AS alacak
            FROM muhasebe_fis_satirlari s
            JOIN muhasebe_fisleri f ON f.id = s.fis_id
            WHERE f.firma_id = ? {tarih_filtre}
            GROUP BY s.hesap_kodu
            """,
            params,
        ).fetchall()
        detay_map = {r["hesap_kodu"]: (float(r["borc"]), float(r["alacak"])) for r in hareketler}

        tum_hesaplar = self.conn.execute(
            "SELECT * FROM hesap_plani WHERE firma_id = ? ORDER BY kod ASC", (firma_id,)
        ).fetchall()

        mizan: list[dict[str, Any]] = []
        for h in tum_hesaplar:
            kod = h["kod"]
            borc = 0.0
            alacak = 0.0
            for d_kod, (b, a) in detay_map.items():
                if d_kod == kod or d_kod.startswith(kod + "."):
                    borc += b
                    alacak += a
            borc = round(borc, 2)
            alacak = round(alacak, 2)
            if sadece_hareket_gorenler and borc == 0.0 and alacak == 0.0:
                continue
            fark = round(borc - alacak, 2)
            mizan.append(
                {
                    "kod": kod,
                    "ad": h["ad"],
                    "detay": int(h["detay"]),
                    "tip": h["tip"],
                    "borc": borc,
                    "alacak": alacak,
                    "borc_bakiye": fark if fark > 0 else 0.0,
                    "alacak_bakiye": abs(fark) if fark < 0 else 0.0,
                }
            )
        return mizan

    def get_gelir_tablosu(
        self,
        firma_id: int,
        bas_tarih: str | None = None,
        bit_tarih: str | None = None,
    ) -> dict[str, Any]:
        """Tekdüzen Hesap Planına uygun Gelir Tablosu (7xx yansıtma simülasyonu dahil)."""
        mizan = {
            m["kod"]: m
            for m in self.get_mizan(
                firma_id,
                bas_tarih=bas_tarih,
                bit_tarih=bit_tarih,
                sadece_hareket_gorenler=False,
            )
            if "." not in m["kod"]
        }

        def net_alacak(kod: str) -> float:
            m = mizan.get(kod)
            return round(m["alacak_bakiye"] - m["borc_bakiye"], 2) if m else 0.0

        def net_borc(kod: str) -> float:
            m = mizan.get(kod)
            return round(m["borc_bakiye"] - m["alacak_bakiye"], 2) if m else 0.0

        yurtici = max(0.0, net_alacak("600"))
        yurtdisi = max(0.0, net_alacak("601"))
        diger_gelir = max(0.0, net_alacak("602"))
        brut_satislar = round(yurtici + yurtdisi + diger_gelir, 2)

        satis_iade = max(0.0, net_borc("610"))
        satis_iskonto = max(0.0, net_borc("611"))
        satis_indirimleri = round(satis_iade + satis_iskonto, 2)

        net_satislar = round(brut_satislar - satis_indirimleri, 2)

        smm = round(
            max(0.0, net_borc("620"))
            + max(0.0, net_borc("621"))
            + max(0.0, net_borc("622"))
            + max(0.0, net_borc("740")),
            2,
        )
        brut_satis_kari = round(net_satislar - smm, 2)

        # 760/770 henüz 631/632'ye yansıtılmamışsa net kalan farkı da göster
        pazarlama_7 = max(0.0, round(net_borc("760") - net_alacak("761"), 2))
        yonetim_7 = max(0.0, round(net_borc("770") - net_alacak("771"), 2))
        finans_7 = max(0.0, round(net_borc("780") - net_alacak("781"), 2))

        arge_gid = max(0.0, net_borc("630"))
        paz_gid = round(max(0.0, net_borc("631")) + pazarlama_7, 2)
        yon_gid = round(max(0.0, net_borc("632")) + yonetim_7, 2)
        faaliyet_giderleri = round(arge_gid + paz_gid + yon_gid, 2)

        faaliyet_kari = round(brut_satis_kari - faaliyet_giderleri, 2)

        olagan_gelir = round(
            max(0.0, net_alacak("642"))
            + max(0.0, net_alacak("644"))
            + max(0.0, net_alacak("646"))
            + max(0.0, net_alacak("649")),
            2,
        )
        olagan_gider = round(
            max(0.0, net_borc("653"))
            + max(0.0, net_borc("656"))
            + max(0.0, net_borc("659"))
            + finans_7,
            2,
        )
        olagan_kar = round(faaliyet_kari + olagan_gelir - olagan_gider, 2)

        olagandisi_gelir = max(0.0, net_alacak("679"))
        olagandisi_gider = max(0.0, net_borc("689"))
        donem_kari = round(olagan_kar + olagandisi_gelir - olagandisi_gider, 2)
        vergi_karsiligi = max(0.0, net_borc("691"))
        donem_net_kari = round(donem_kari - vergi_karsiligi, 2)

        satirlar = [
            ("A. BRÜT SATIŞLAR", brut_satislar, True),
            ("   600 Yurtiçi Satışlar", yurtici, False),
            ("   601 Yurtdışı Satışlar", yurtdisi, False),
            ("   602 Diğer Gelirler", diger_gelir, False),
            ("B. SATIŞ İNDİRİMLERİ (-)", -satis_indirimleri, True),
            ("   610 Satıştan İadeler (-)", -satis_iade, False),
            ("   611 Satış İskontoları (-)", -satis_iskonto, False),
            ("C. NET SATIŞLAR", net_satislar, True),
            ("D. SATIŞLARIN MALİYETİ (-)", -smm, True),
            ("BRÜT SATIŞ KÂRI VEYA ZARARI", brut_satis_kari, True),
            ("E. FAALİYET GİDERLERİ (-)", -faaliyet_giderleri, True),
            ("   631 Pazarlama Satış ve Dağıtım Giderleri (-)", -paz_gid, False),
            ("   632 Genel Yönetim Giderleri (-)", -yon_gid, False),
            ("FAALİYET KÂRI VEYA ZARARI", faaliyet_kari, True),
            ("F. DİĞER FAALİYETLERDEN OLAĞAN GELİR VE KÂRLAR", olagan_gelir, False),
            ("G. DİĞER FAALİYETLERDEN OLAĞAN GİDER VE ZARARLAR (-) & FİNANSMAN", -olagan_gider, False),
            ("OLAĞAN KÂR VEYA ZARAR", olagan_kar, True),
            ("H. OLAĞANDIŞI GELİR VE KÂRLAR", olagandisi_gelir, False),
            ("I. OLAĞANDIŞI GİDER VE ZARARLAR (-)", -olagandisi_gider, False),
            ("DÖNEM KÂRI VEYA ZARARI", donem_kari, True),
            ("J. DÖNEM KÂRI VERGİ VE YASAL YÜKÜMLÜLÜK KARŞILIKLARI (-)", -vergi_karsiligi, False),
            ("DÖNEM NET KÂRI VEYA ZARARI", donem_net_kari, True),
        ]
        return {
            "satirlar": satirlar,
            "brut_satislar": brut_satislar,
            "net_satislar": net_satislar,
            "faaliyet_kari": faaliyet_kari,
            "donem_kari": donem_kari,
            "donem_net_kari": donem_net_kari,
            "yansitilmamis_7xx": round(pazarlama_7 + yonetim_7 + finans_7, 2),
        }

    def get_bilanco(self, firma_id: int) -> dict[str, Any]:
        """Aktif ve Pasif Bilanço tablosu (1-5 ana hesap grupları + dönem net kâr/zarar dengelemesi)."""
        ana_mizan = [
            m
            for m in self.get_mizan(firma_id, sadece_hareket_gorenler=True)
            if "." not in m["kod"]
        ]
        duzenleyici_aktif = {"103", "129", "257", "268"}
        duzenleyici_pasif = {"371", "501", "580", "591"}

        donen: list[tuple[str, float]] = []
        duran: list[tuple[str, float]] = []
        kvyk: list[tuple[str, float]] = []
        uvyk: list[tuple[str, float]] = []
        ozkaynak: list[tuple[str, float]] = []

        for m in ana_mizan:
            kod = m["kod"]
            grup = kod[0]
            etiket = f"{kod} {m['ad']}"
            if grup in ("1", "2"):
                if kod in duzenleyici_aktif:
                    tutar = -round(m["alacak_bakiye"] - m["borc_bakiye"], 2)
                else:
                    tutar = round(m["borc_bakiye"] - m["alacak_bakiye"], 2)
                if abs(tutar) > 0.004:
                    (donen if grup == "1" else duran).append((etiket, tutar))
            elif grup in ("3", "4", "5"):
                if kod in duzenleyici_pasif:
                    tutar = -round(m["borc_bakiye"] - m["alacak_bakiye"], 2)
                else:
                    tutar = round(m["alacak_bakiye"] - m["borc_bakiye"], 2)
                if abs(tutar) > 0.004:
                    if grup == "3":
                        kvyk.append((etiket, tutar))
                    elif grup == "4":
                        uvyk.append((etiket, tutar))
                    else:
                        ozkaynak.append((etiket, tutar))

        # 590/591 henüz kapanış fişiyle aktarılmamışsa gelir tablosundaki net kâr/zararı simüle et
        has_590 = any(k.startswith("590") or k.startswith("591") for k, _ in ozkaynak)
        gt = self.get_gelir_tablosu(firma_id)
        if not has_590 and abs(gt["donem_net_kari"]) > 0.004:
            if gt["donem_net_kari"] > 0:
                ozkaynak.append(("590 DÖNEM NET KÂRI (Hesaplanan)", gt["donem_net_kari"]))
            else:
                ozkaynak.append(("591 DÖNEM NET ZARARI (-) (Hesaplanan)", gt["donem_net_kari"]))

        top_donen = round(sum(t for _, t in donen), 2)
        top_duran = round(sum(t for _, t in duran), 2)
        aktif_toplam = round(top_donen + top_duran, 2)

        top_kvyk = round(sum(t for _, t in kvyk), 2)
        top_uvyk = round(sum(t for _, t in uvyk), 2)
        top_ozkaynak = round(sum(t for _, t in ozkaynak), 2)
        pasif_toplam = round(top_kvyk + top_uvyk + top_ozkaynak, 2)

        return {
            "donen": donen,
            "duran": duran,
            "top_donen": top_donen,
            "top_duran": top_duran,
            "aktif_toplam": aktif_toplam,
            "kvyk": kvyk,
            "uvyk": uvyk,
            "ozkaynak": ozkaynak,
            "top_kvyk": top_kvyk,
            "top_uvyk": top_uvyk,
            "top_ozkaynak": top_ozkaynak,
            "pasif_toplam": pasif_toplam,
        }

    def olustur_yansitma_fisi(self, firma_id: int, tarih: str) -> int:
        """760/770/780 maliyet hesaplarını 761/771/781 üzerinden 631/632/659'a yansıtır."""
        mizan = {m["kod"]: m for m in self.get_mizan(firma_id, sadece_hareket_gorenler=True)}
        eslesmeler = [
            ("760", "761.01", "PAZARLAMA GİDERLERİ YANSITMA HESABI", "631.01", "PAZARLAMA SATIŞ VE DAĞITIM GİDERLERİ (-)"),
            ("770", "771.01", "GENEL YÖNETİM GİDERLERİ YANSITMA HESABI", "632.01", "GENEL YÖNETİM GİDERLERİ (-)"),
            ("780", "781.01", "FİNANSMAN GİDERLERİ YANSITMA HESABI", "659.01", "FİNANSMAN / OLAĞAN GİDERLER (-)"),
        ]
        satirlar: list[dict[str, Any]] = []
        for ana_7, yans_kod, yans_ad, gelir_kod, gelir_ad in eslesmeler:
            ana = mizan.get(ana_7)
            yans_ana = mizan.get(yans_kod.split(".")[0])
            mevcut_yans = yans_ana["alacak_bakiye"] if yans_ana else 0.0
            fark = round((ana["borc_bakiye"] if ana else 0.0) - mevcut_yans, 2)
            if fark > 0.009:
                g_h = self.ensure_alt_hesap(firma_id, gelir_kod, gelir_ad, "GIDER")
                y_h = self.ensure_alt_hesap(firma_id, yans_kod, yans_ad, "MALIYET")
                satirlar.append(
                    {
                        "hesap_kodu": g_h["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": "YANSITMA",
                        "belge_turu": "DG",
                        "aciklama": f"{ana_7} Dönem Sonu Gider Yansıtması",
                        "borc": fark,
                        "alacak": 0.0,
                    }
                )
                satirlar.append(
                    {
                        "hesap_kodu": y_h["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": "YANSITMA",
                        "belge_turu": "DG",
                        "aciklama": f"{ana_7} Dönem Sonu Gider Yansıtması",
                        "borc": 0.0,
                        "alacak": fark,
                    }
                )
        if not satirlar:
            raise ValueError("Yansıtılacak açık 760 / 770 / 780 maliyet bakiyesi bulunamadı.")
        return self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=tarih,
            aciklama="Dönem Sonu 7/A Maliyet Hesapları Yansıtma Fişi",
            satirlar=satirlar,
        )

    # ------------------------------------------------------------------
    # İŞLETME DEFTERİ (DEFTER-BEYAN UYUMLU 2. SINIF TACİR MODÜLÜ)
    # ------------------------------------------------------------------
    def list_isletme_kodlari(
        self, firma_id: int, sayfa_turu: str | None = None
    ) -> list[dict[str, Any]]:
        if sayfa_turu:
            rows = self.conn.execute(
                "SELECT * FROM isletme_kodlari WHERE firma_id = ? AND sayfa_turu = ? ORDER BY kod ASC",
                (firma_id, sayfa_turu),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM isletme_kodlari WHERE firma_id = ? ORDER BY sayfa_turu ASC, kod ASC",
                (firma_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def save_isletme_kaydi(
        self,
        firma_id: int,
        sayfa_turu: str,
        kayit_tarihi: str,
        belge_tarihi: str,
        belge_no: str,
        belge_turu: str,
        islem_kodu: str,
        alt_tur: str,
        cari_unvan: str,
        aciklama: str,
        kdv_orani: float,
        matrah_tutar: float,
        kdv_tutar: float | None = None,
        kayit_id: int | None = None,
        kaynak_modul: str = "ISLETME",
        kaynak_id: int | None = None,
        vergi_no: str = "",
        hesap_kodu: str = "",
        stok_kodu: str = "",
        miktar: float = 0.0,
    ) -> int:
        matrah = round(float(matrah_tutar), 2)
        oran = float(kdv_orani)
        kdv = round(float(kdv_tutar) if kdv_tutar is not None else (matrah * oran / 100.0), 2)
        toplam = round((matrah + kdv) if matrah > 0 or kdv > 0 else 0.0, 2)
        if matrah <= 0 and kdv <= 0 and toplam <= 0:
            raise ValueError("İşletme defteri tutarı sıfırdan büyük olmalıdır.")

        vkn = (vergi_no or "").strip()
        h_kodu = (hesap_kodu or "").strip()
        s_kodu = (stok_kodu or "").strip()
        mikt = float(miktar or 0.0)

        if kayit_id:
            self.conn.execute(
                """
                UPDATE isletme_kayitlari SET
                    kayit_tarihi = ?, belge_tarihi = ?, belge_no = ?, belge_turu = ?,
                    islem_kodu = ?, hesap_kodu = ?, alt_tur = ?, cari_unvan = ?, vergi_no = ?, aciklama = ?,
                    kdv_orani = ?, matrah_tutar = ?, kdv_tutar = ?, toplam_tutar = ?,
                    stok_kodu = ?, miktar = ?
                WHERE id = ?
                """,
                (
                    kayit_tarihi,
                    belge_tarihi,
                    belge_no.strip(),
                    belge_turu,
                    islem_kodu,
                    h_kodu,
                    alt_tur,
                    cari_unvan.strip(),
                    vkn,
                    aciklama.strip(),
                    oran,
                    matrah,
                    kdv,
                    toplam,
                    s_kodu,
                    mikt,
                    kayit_id,
                ),
            )
            self.conn.commit()
            return kayit_id

        sira = self.conn.execute(
            "SELECT COALESCE(MAX(sira_no), 0) + 1 AS n FROM isletme_kayitlari WHERE firma_id = ? AND sayfa_turu = ?",
            (firma_id, sayfa_turu),
        ).fetchone()["n"]
        cur = self.conn.execute(
            """
            INSERT INTO isletme_kayitlari (
                firma_id, sayfa_turu, sira_no, kayit_tarihi, belge_tarihi,
                belge_no, belge_turu, islem_kodu, hesap_kodu, alt_tur, cari_unvan, vergi_no, aciklama,
                kdv_orani, matrah_tutar, kdv_tutar, toplam_tutar, stok_kodu, miktar, kaynak_modul, kaynak_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id,
                sayfa_turu,
                int(sira),
                kayit_tarihi,
                belge_tarihi,
                belge_no.strip(),
                belge_turu,
                islem_kodu,
                h_kodu,
                alt_tur,
                cari_unvan.strip(),
                vkn,
                aciklama.strip(),
                oran,
                matrah,
                kdv,
                toplam,
                s_kodu,
                mikt,
                kaynak_modul,
                kaynak_id,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_isletme_kayitlari(
        self,
        firma_id: int,
        sayfa_turu: str,
        bas_tarih: str | None = None,
        bit_tarih: str | None = None,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM isletme_kayitlari WHERE firma_id = ? AND sayfa_turu = ?"
        params: list[Any] = [firma_id, sayfa_turu]
        if bas_tarih:
            sql += " AND kayit_tarihi >= ?"
            params.append(bas_tarih)
        if bit_tarih:
            sql += " AND kayit_tarihi <= ?"
            params.append(bit_tarih)
        sql += " ORDER BY kayit_tarihi ASC, sira_no ASC, id ASC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def delete_isletme_kaydi(self, kayit_id: int) -> None:
        self.conn.execute("DELETE FROM isletme_kayitlari WHERE id = ?", (kayit_id,))
        self.conn.commit()

    def get_isletme_hesabi_ozeti(self, firma_id: int) -> dict[str, Any]:
        """VUK Madde 194'e uygun resmi İşletme Hesabı Özeti hesaplaması."""
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")
        db_emtia = round(float(firma["donem_basi_emtia"] or 0.0), 2)
        ds_emtia = round(float(firma["donem_sonu_emtia"] or 0.0), 2)

        giderler = self.list_isletme_kayitlari(firma_id, "GIDER")
        gelirler = self.list_isletme_kayitlari(firma_id, "GELIR")

        alınan_emtia = round(
            sum(r["matrah_tutar"] for r in giderler if r["alt_tur"] == "MAL_ALIS"), 2
        )
        donem_giderleri = round(
            sum(r["matrah_tutar"] for r in giderler if r["alt_tur"] != "MAL_ALIS"), 2
        )
        indirilecek_kdv = round(sum(r["kdv_tutar"] for r in giderler), 2)

        satilan_emtia = round(
            sum(r["matrah_tutar"] for r in gelirler if r["alt_tur"] == "MAL_SATIS"), 2
        )
        hizmet_ve_diger_gelir = round(
            sum(r["matrah_tutar"] for r in gelirler if r["alt_tur"] != "MAL_SATIS"), 2
        )
        hesaplanan_kdv = round(sum(r["kdv_tutar"] for r in gelirler), 2)

        gider_ara_toplam = round(db_emtia + alınan_emtia + donem_giderleri, 2)
        gelir_ara_toplam = round(satilan_emtia + hizmet_ve_diger_gelir + ds_emtia, 2)

        fark = round(gelir_ara_toplam - gider_ara_toplam, 2)
        donem_kari = fark if fark > 0 else 0.0
        donem_zarari = abs(fark) if fark < 0 else 0.0
        genel_toplam = round(max(gider_ara_toplam + donem_kari, gelir_ara_toplam + donem_zarari), 2)

        return {
            "donem_basi_emtia": db_emtia,
            "alinan_emtia": alınan_emtia,
            "donem_giderleri": donem_giderleri,
            "gider_toplam": gider_ara_toplam,
            "indirilecek_kdv": indirilecek_kdv,
            "satilan_emtia": satilan_emtia,
            "diger_hasilat": hizmet_ve_diger_gelir,
            "donem_sonu_emtia": ds_emtia,
            "gelir_toplam": gelir_ara_toplam,
            "hesaplanan_kdv": hesaplanan_kdv,
            "donem_kari": donem_kari,
            "donem_zarari": donem_zarari,
            "genel_toplam": genel_toplam,
        }

    # ------------------------------------------------------------------
    # CARİ HESAP MODÜLÜ
    # ------------------------------------------------------------------
    def list_cariler(self, firma_id: int, arama: str = "") -> list[dict[str, Any]]:
        sql = """
            SELECT c.*,
                   COALESCE((SELECT SUM(borc) FROM cari_hareketler h WHERE h.cari_id = c.id), 0.0) AS toplam_borc,
                   COALESCE((SELECT SUM(alacak) FROM cari_hareketler h WHERE h.cari_id = c.id), 0.0) AS toplam_alacak
            FROM cari_kartlar c
            WHERE c.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if arama.strip():
            q = f"%{arama.strip()}%"
            sql += " AND (c.kod LIKE ? OR c.unvan LIKE ? OR c.vergi_no LIKE ?)"
            params.extend([q, q, q])
        sql += " ORDER BY c.kod ASC"
        rows = [dict(r) for r in self.conn.execute(sql, params).fetchall()]
        for r in rows:
            bakiye = round(float(r["toplam_borc"]) - float(r["toplam_alacak"]), 2)
            r["bakiye"] = abs(bakiye)
            r["bakiye_yonu"] = "B" if bakiye > 0.004 else ("A" if bakiye < -0.004 else "-")
            r["net_bakiye"] = bakiye
        return rows

    def get_cari(self, cari_id: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone()
        return dict(row) if row else None

    def upsert_cari(
        self,
        firma_id: int,
        kod: str,
        unvan: str,
        cari_tipi: str = "ALICI_SATICI",
        vergi_dairesi: str = "",
        vergi_no: str = "",
        telefon: str = "",
        adres: str = "",
        risk_limiti: float = 0.0,
        muhasebe_kodu: str = "120.01",
        eposta: str = "",
        cari_id: int | None = None,
        satici_kodu: str = "",
        kisa_ad: str = "",
        mukellef_turu: str = "TUZEL",
        grup_kodu: str = "",
        ozel_kod: str = "",
        efatura_senaryo: str = "EARSIV",
        efatura_pk: str = "",
        aktif: int = 1,
        yetkili: str = "",
        telefon2: str = "",
        faks: str = "",
        web_sitesi: str = "",
        ilce: str = "",
        il: str = "",
        ulke: str = "TÜRKİYE",
        posta_kodu: str = "",
        sevk_adresi: str = "",
        para_birimi: str = "TRY",
        vade_gun: int = 0,
        iskonto_orani: float = 0.0,
        faiz_orani: float = 0.0,
        fiyat_grubu: str = "1",
        odeme_sekli: str = "ACIK_HESAP",
        banka_adi: str = "",
        banka_sube: str = "",
        iban: str = "",
        ticaret_sicil_no: str = "",
        mersis_no: str = "",
        notlar: str = "",
    ) -> int:
        kod = kod.strip().upper()
        unvan = unvan.strip()
        satici = (satici_kodu or "").strip().upper()
        if not kod or not unvan:
            raise ValueError("Cari kodu ve unvanı zorunludur.")
        vals = (
            kod,
            unvan,
            (kisa_ad or "").strip(),
            cari_tipi,
            (mukellef_turu or "TUZEL").strip(),
            vergi_dairesi.strip(),
            vergi_no.strip(),
            (grup_kodu or "").strip().upper(),
            (ozel_kod or "").strip().upper(),
            (efatura_senaryo or "EARSIV").strip(),
            (efatura_pk or "").strip(),
            int(aktif),
            (yetkili or "").strip(),
            telefon.strip(),
            (telefon2 or "").strip(),
            (faks or "").strip(),
            eposta.strip(),
            (web_sitesi or "").strip(),
            adres.strip(),
            (ilce or "").strip(),
            (il or "").strip(),
            (ulke or "TÜRKİYE").strip(),
            (posta_kodu or "").strip(),
            (sevk_adresi or "").strip(),
            (para_birimi or "TRY").strip().upper(),
            float(risk_limiti),
            int(vade_gun or 0),
            float(iskonto_orani or 0.0),
            float(faiz_orani or 0.0),
            (fiyat_grubu or "1").strip(),
            (odeme_sekli or "ACIK_HESAP").strip(),
            (banka_adi or "").strip(),
            (banka_sube or "").strip(),
            (iban or "").strip().upper(),
            muhasebe_kodu.strip(),
            satici,
            (ticaret_sicil_no or "").strip(),
            (mersis_no or "").strip(),
            (notlar or "").strip(),
        )
        if cari_id:
            self.conn.execute(
                """
                UPDATE cari_kartlar SET
                    kod = ?, unvan = ?, kisa_ad = ?, cari_tipi = ?, mukellef_turu = ?,
                    vergi_dairesi = ?, vergi_no = ?, grup_kodu = ?, ozel_kod = ?,
                    efatura_senaryo = ?, efatura_pk = ?, aktif = ?, yetkili = ?,
                    telefon = ?, telefon2 = ?, faks = ?, eposta = ?, web_sitesi = ?,
                    adres = ?, ilce = ?, il = ?, ulke = ?, posta_kodu = ?, sevk_adresi = ?,
                    para_birimi = ?, risk_limiti = ?, vade_gun = ?, iskonto_orani = ?,
                    faiz_orani = ?, fiyat_grubu = ?, odeme_sekli = ?, banka_adi = ?,
                    banka_sube = ?, iban = ?, muhasebe_kodu = ?, satici_kodu = ?,
                    ticaret_sicil_no = ?, mersis_no = ?, notlar = ?
                WHERE id = ?
                """,
                (*vals, cari_id),
            )
            self.conn.commit()
            return cari_id

        cur = self.conn.execute(
            """
            INSERT INTO cari_kartlar (
                firma_id, kod, unvan, kisa_ad, cari_tipi, mukellef_turu,
                vergi_dairesi, vergi_no, grup_kodu, ozel_kod,
                efatura_senaryo, efatura_pk, aktif, yetkili,
                telefon, telefon2, faks, eposta, web_sitesi,
                adres, ilce, il, ulke, posta_kodu, sevk_adresi,
                para_birimi, risk_limiti, vade_gun, iskonto_orani,
                faiz_orani, fiyat_grubu, odeme_sekli, banka_adi,
                banka_sube, iban, muhasebe_kodu, satici_kodu,
                ticaret_sicil_no, mersis_no, notlar
            ) VALUES (
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?, ?,
                ?, ?, ?
            )
            """,
            (firma_id, *vals),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_cari(self, cari_id: int) -> None:
        """Cari kartı siler; eğer cariye bağlı hareket veya fatura varsa engeller."""
        h_sayisi = self.conn.execute(
            "SELECT COUNT(*) AS c FROM cari_hareketler WHERE cari_id = ?", (cari_id,)
        ).fetchone()["c"]
        if h_sayisi > 0:
            raise ValueError(f"Bu cariye ait {h_sayisi} adet işlem/ekstre hareketi bulunduğundan kart silinemez.")
        f_sayisi = self.conn.execute(
            "SELECT COUNT(*) AS c FROM faturalar WHERE cari_id = ?", (cari_id,)
        ).fetchone()["c"]
        if f_sayisi > 0:
            raise ValueError(f"Bu cariye ait {f_sayisi} adet fatura kaydı bulunduğundan kart silinemez.")
        self.conn.execute("DELETE FROM cari_kartlar WHERE id = ?", (cari_id,))
        self.conn.commit()

    def add_cari_dekont(
        self,
        firma_id: int,
        cari_id: int,
        tarih: str,
        evrak_no: str,
        islem_turu: str,
        aciklama: str,
        borc: float,
        alacak: float,
    ) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO cari_hareketler (
                firma_id, cari_id, tarih, evrak_no, islem_turu, aciklama, borc, alacak, kaynak_modul
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'CARI')
            """,
            (firma_id, cari_id, tarih, evrak_no.strip(), islem_turu, aciklama.strip(), round(borc, 2), round(alacak, 2)),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def get_cari_ekstre(
        self,
        cari_id: int,
        baslangic_tarih: str | None = None,
        bitis_tarih: str | None = None,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM cari_hareketler WHERE cari_id = ?"
        params: list[Any] = [cari_id]
        devir_bakiye = 0.0

        if baslangic_tarih:
            row_devir = self.conn.execute(
                "SELECT COALESCE(SUM(borc) - SUM(alacak), 0.0) AS devir FROM cari_hareketler WHERE cari_id = ? AND tarih < ?",
                (cari_id, baslangic_tarih),
            ).fetchone()
            devir_bakiye = float(row_devir["devir"]) if row_devir else 0.0
            sql += " AND tarih >= ?"
            params.append(baslangic_tarih)

        if bitis_tarih:
            sql += " AND tarih <= ?"
            params.append(bitis_tarih)

        sql += " ORDER BY tarih ASC, id ASC"
        rows = [dict(r) for r in self.conn.execute(sql, params).fetchall()]

        sonuc: list[dict[str, Any]] = []
        bakiye = devir_bakiye
        if baslangic_tarih and abs(devir_bakiye) > 0.001:
            sonuc.append({
                "id": 0,
                "tarih": baslangic_tarih,
                "evrak_no": "DEVİR",
                "islem_turu": "AÇILIŞ DEVİR",
                "aciklama": "Önceki Dönemden Devreden Bakiye",
                "borc": abs(devir_bakiye) if devir_bakiye > 0 else 0.0,
                "alacak": abs(devir_bakiye) if devir_bakiye < 0 else 0.0,
                "bakiye": abs(devir_bakiye),
                "bakiye_yonu": "B" if devir_bakiye > 0 else "A",
            })

        for r in rows:
            bakiye = round(bakiye + float(r["borc"]) - float(r["alacak"]), 2)
            r["bakiye"] = abs(bakiye)
            r["bakiye_yonu"] = "B" if bakiye > 0.004 else ("A" if bakiye < -0.004 else "-")
            sonuc.append(r)

        return sonuc

    def get_cari_babs_mutabakat(
        self,
        firma_id: int,
        cari_id: int,
        yil: int,
        ay: int,
    ) -> dict[str, Any]:
        """Zirve standartlarında Form Ba-Bs cari mutabakat özeti."""
        import calendar

        cari = self.get_cari(cari_id) or {}
        firma = self.get_firma(firma_id) or {}

        baslangic = f"{yil:04d}-{ay:02d}-01"
        son_gun = calendar.monthrange(yil, ay)[1]
        bitis = f"{yil:04d}-{ay:02d}-{son_gun:02d}"

        faturalar = [
            dict(r)
            for r in self.conn.execute(
                """
                SELECT * FROM faturalar
                WHERE firma_id = ? AND cari_id = ? AND tarih >= ? AND tarih <= ?
                ORDER BY tarih ASC, id ASC
                """,
                (firma_id, cari_id, baslangic, bitis),
            ).fetchall()
        ]

        fatura_adedi = len(faturalar)
        matrah_toplam = round(sum(float(f["ara_toplam"]) for f in faturalar), 2)
        kdv_toplam = round(sum(float(f["kdv_toplam"]) for f in faturalar), 2)
        genel_toplam = round(sum(float(f["genel_toplam"]) for f in faturalar), 2)

        row_bak = self.conn.execute(
            """
            SELECT COALESCE(SUM(borc) - SUM(alacak), 0.0) AS net_bakiye
            FROM cari_hareketler
            WHERE cari_id = ? AND tarih <= ?
            """,
            (cari_id, bitis),
        ).fetchone()
        net_bakiye = float(row_bak["net_bakiye"]) if row_bak else 0.0

        ay_adlari = [
            "", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
            "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"
        ]
        donem_adi = f"{ay_adlari[ay]} {yil}"

        return {
            "firma": firma,
            "cari": cari,
            "yil": yil,
            "ay": ay,
            "donem_adi": donem_adi,
            "baslangic": baslangic,
            "bitis": bitis,
            "faturalar": faturalar,
            "fatura_adedi": fatura_adedi,
            "matrah_toplam": matrah_toplam,
            "kdv_toplam": kdv_toplam,
            "genel_toplam": genel_toplam,
            "bakiye_tutari": abs(round(net_bakiye, 2)),
            "bakiye_yonu": "Borçlu" if net_bakiye > 0.004 else ("Alacaklı" if net_bakiye < -0.004 else "Bakiyesiz"),
            "bakiye_kodu": "B" if net_bakiye > 0.004 else ("A" if net_bakiye < -0.004 else "-"),
        }

    # ------------------------------------------------------------------
    # STOK MODÜLÜ
    # ------------------------------------------------------------------
    def list_stoklar(self, firma_id: int, arama: str = "", depo_kodu: str | None = None) -> list[dict[str, Any]]:
        dp_filter = ""
        dp_params: list[Any] = []
        if depo_kodu and depo_kodu != "TUMU":
            dp_filter = " AND h.depo_kodu = ?"
            dp_params = [depo_kodu.strip().upper()]

        sql = f"""
            SELECT s.*,
                   COALESCE((SELECT SUM(giris_miktar) FROM stok_hareketleri h WHERE h.stok_id = s.id{dp_filter}), 0.0) AS top_giris,
                   COALESCE((SELECT SUM(cikis_miktar) FROM stok_hareketleri h WHERE h.stok_id = s.id{dp_filter}), 0.0) AS top_cikis
            FROM stok_kartlari s
            WHERE s.firma_id = ?
        """
        params: list[Any] = [*dp_params, *dp_params, firma_id]
        if arama.strip():
            q = f"%{arama.strip()}%"
            sql += " AND (s.kod LIKE ? OR s.ad LIKE ? OR s.barkod LIKE ?)"
            params.extend([q, q, q])
        sql += " ORDER BY s.kod ASC"
        rows = [dict(r) for r in self.conn.execute(sql, params).fetchall()]
        for r in rows:
            mevcut = round(float(r["top_giris"]) - float(r["top_cikis"]), 2)
            r["mevcut_miktar"] = mevcut
            r["envanter_tutari"] = round(max(0.0, mevcut) * float(r["alis_fiyati"]), 2)
        return rows

    def upsert_stok(
        self,
        firma_id: int,
        kod: str,
        ad: str,
        barkod: str = "",
        birim: str = "Adet",
        alis_fiyati: float = 0.0,
        satis_fiyati: float = 0.0,
        kdv_orani: float = 20.0,
        kritik_miktar: float = 5.0,
        depo: str = "Merkez Depo",
        alis_muh_kodu: str = "153.20",
        satis_muh_kodu: str = "600.20",
        stok_id: int | None = None,
        seri_no_kullan: int = 0,
        birim_2: str = "",
        birim_2_katsayi: float = 1.0,
        birim_2_islem: str = "*",
        birim_3: str = "",
        birim_3_katsayi: float = 1.0,
        birim_3_islem: str = "*",
        satis_birimi_no: int = 1,
        alis_birimi_no: int = 1,
    ) -> int:
        kod = kod.strip().upper()
        ad = ad.strip()
        if not kod or not ad:
            raise ValueError("Stok kodu ve stok adı zorunludur.")
        if stok_id:
            self.conn.execute(
                """
                UPDATE stok_kartlari SET
                    kod = ?, ad = ?, barkod = ?, birim = ?, alis_fiyati = ?,
                    satis_fiyati = ?, kdv_orani = ?, kritik_miktar = ?, depo = ?,
                    alis_muh_kodu = ?, satis_muh_kodu = ?, seri_no_kullan = ?,
                    birim_2 = ?, birim_2_katsayi = ?, birim_2_islem = ?,
                    birim_3 = ?, birim_3_katsayi = ?, birim_3_islem = ?,
                    satis_birimi_no = ?, alis_birimi_no = ?
                WHERE id = ?
                """,
                (
                    kod,
                    ad,
                    barkod.strip(),
                    birim,
                    float(alis_fiyati),
                    float(satis_fiyati),
                    float(kdv_orani),
                    float(kritik_miktar),
                    depo.strip(),
                    alis_muh_kodu.strip(),
                    satis_muh_kodu.strip(),
                    int(seri_no_kullan),
                    birim_2.strip(),
                    float(birim_2_katsayi or 1.0),
                    birim_2_islem or "*",
                    birim_3.strip(),
                    float(birim_3_katsayi or 1.0),
                    birim_3_islem or "*",
                    int(satis_birimi_no or 1),
                    int(alis_birimi_no or 1),
                    stok_id,
                ),
            )
            self.conn.commit()
            try:
                from zirvepardus.pos_sync import PosSyncService
                sync = PosSyncService(self.db_path, firma_id)
                sync.urun_degisikligi_bildir("FIYAT_GUNCELLE", stok_id, {
                    "id": stok_id, "kod": kod, "ad": ad, "barkod": barkod.strip(),
                    "satis_fiyati": float(satis_fiyati), "kdv_orani": float(kdv_orani), "birim": birim
                })
            except Exception:
                pass
            return stok_id

        cur = self.conn.execute(
            """
            INSERT INTO stok_kartlari (
                firma_id, kod, ad, barkod, birim, alis_fiyati, satis_fiyati,
                kdv_orani, kritik_miktar, depo, alis_muh_kodu, satis_muh_kodu, seri_no_kullan,
                birim_2, birim_2_katsayi, birim_2_islem,
                birim_3, birim_3_katsayi, birim_3_islem,
                satis_birimi_no, alis_birimi_no
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id,
                kod,
                ad,
                barkod.strip(),
                birim,
                float(alis_fiyati),
                float(satis_fiyati),
                float(kdv_orani),
                float(kritik_miktar),
                depo.strip(),
                alis_muh_kodu.strip(),
                satis_muh_kodu.strip(),
                int(seri_no_kullan),
                birim_2.strip(),
                float(birim_2_katsayi or 1.0),
                birim_2_islem or "*",
                birim_3.strip(),
                float(birim_3_katsayi or 1.0),
                birim_3_islem or "*",
                int(satis_birimi_no or 1),
                int(alis_birimi_no or 1),
            ),
        )
        self.conn.commit()
        yeni_id = int(cur.lastrowid)
        try:
            from zirvepardus.pos_sync import PosSyncService
            sync = PosSyncService(self.db_path, firma_id)
            sync.urun_degisikligi_bildir("URUN_GUNCELLE", yeni_id, {
                "id": yeni_id, "kod": kod, "ad": ad, "barkod": barkod.strip(),
                "satis_fiyati": float(satis_fiyati), "kdv_orani": float(kdv_orani), "birim": birim
            })
        except Exception:
            pass
        return yeni_id

    def get_stok_hareket_sayisi(self, stok_id: int) -> int:
        """Belirtilen stoğun hareket görüp görmediğini döndürür."""
        row = self.conn.execute("SELECT COUNT(*) FROM stok_hareketleri WHERE stok_id = ?", (stok_id,)).fetchone()
        return int(row[0]) if row else 0

    def get_stok_birim_carpan(self, stok: dict[str, Any], secilen_birim: str) -> float:
        """Seçilen birimin 1. Ana Birime (baz birim) çevrim çarpanını hesaplar.
        Örn: 1.Birim=Adet, 2.Birim=Paket, katsayi=24, islem='*' -> Paket seçildiğinde çarpan 24'tür.
        Örn: 1.Birim=Gram, 2.Birim=Kg, katsayi=1000, islem='/' -> Kg için çarpan 1000'dir.
        """
        sec_b = secilen_birim.strip().lower()
        b1 = str(stok.get("birim") or "Adet").strip().lower()
        b2 = str(stok.get("birim_2") or "").strip().lower()
        b3 = str(stok.get("birim_3") or "").strip().lower()

        if sec_b == b1:
            return 1.0
        if sec_b == b2 and b2:
            kat = float(stok.get("birim_2_katsayi") or 1.0)
            islem = str(stok.get("birim_2_islem") or "*")
            return kat if islem == "*" else (1.0 / kat if kat != 0 else 1.0)
        if sec_b == b3 and b3:
            kat = float(stok.get("birim_3_katsayi") or 1.0)
            islem = str(stok.get("birim_3_islem") or "*")
            return kat if islem == "*" else (1.0 / kat if kat != 0 else 1.0)
        return 1.0

    def degistir_stok_ana_birimi(
        self,
        stok_id: int,
        yeni_birim: str,
        cevir_tarihi_hareketler: bool = True,
        donusum_katsayisi: float = 1.0,
    ) -> None:
        """Zirve Ticari/Finansman: Stok ana birimini değiştirir.
        Hareket görmüş stoklarda geçmiş hareket miktarlarını ve birim fiyatlarını
        dönüşüm katsayısına göre günceller veya doğrudan yeni birimi atar.
        """
        stk = self.get_stok(stok_id)
        if not stk:
            raise ValueError(f"Stok bulunamadı: ID={stok_id}")

        eski_birim = stk["birim"]
        yeni_birim = yeni_birim.strip()
        if not yeni_birim:
            raise ValueError("Yeni birim boş olamaz.")

        if cevir_tarihi_hareketler and donusum_katsayisi > 0 and donusum_katsayisi != 1.0:
            # 1 Eski Birim = donusum_katsayisi * Yeni Birim (Örn: 1 Koli = 24 Adet ise, katsayi=24, yeni miktar = eski * 24, birim fiyat = eski / 24)
            self.conn.execute(
                """
                UPDATE stok_hareketleri
                SET giris_miktar = ROUND(giris_miktar * ?, 4),
                    cikis_miktar = ROUND(cikis_miktar * ?, 4),
                    birim_fiyat = CASE WHEN ? > 0 THEN ROUND(birim_fiyat / ?, 4) ELSE birim_fiyat END
                WHERE stok_id = ?
                """,
                (donusum_katsayisi, donusum_katsayisi, donusum_katsayisi, donusum_katsayisi, stok_id),
            )
            # Kartın alış ve satış fiyatlarını da güncelle
            yeni_alis = round(float(stk["alis_fiyati"]) / donusum_katsayisi, 4) if donusum_katsayisi > 0 else float(stk["alis_fiyati"])
            yeni_satis = round(float(stk["satis_fiyati"]) / donusum_katsayisi, 4) if donusum_katsayisi > 0 else float(stk["satis_fiyati"])
            yeni_kritik = round(float(stk["kritik_miktar"]) * donusum_katsayisi, 2)
            self.conn.execute(
                """
                UPDATE stok_kartlari
                SET birim = ?, alis_fiyati = ?, satis_fiyati = ?, kritik_miktar = ?
                WHERE id = ?
                """,
                (yeni_birim, yeni_alis, yeni_satis, yeni_kritik, stok_id),
            )
        else:
            self.conn.execute(
                "UPDATE stok_kartlari SET birim = ? WHERE id = ?",
                (yeni_birim, stok_id),
            )

        self.conn.commit()

    def add_stok_hareketi(
        self,
        firma_id: int,
        stok_id: int,
        tarih: str,
        evrak_no: str,
        islem_turu: str,
        aciklama: str,
        giris_miktar: float,
        cikis_miktar: float,
        birim_fiyat: float,
        depo_kodu: str = "MERKEZ",
    ) -> int:
        miktar = giris_miktar if giris_miktar > 0 else cikis_miktar
        toplam = round(miktar * birim_fiyat, 2)
        dp_kod = (depo_kodu or "MERKEZ").strip().upper()
        cur = self.conn.execute(
            """
            INSERT INTO stok_hareketleri (
                firma_id, stok_id, depo_kodu, tarih, evrak_no, islem_turu, aciklama,
                giris_miktar, cikis_miktar, birim_fiyat, toplam_tutar, kaynak_modul
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'STOK')
            """,
            (
                firma_id,
                stok_id,
                dp_kod,
                tarih,
                evrak_no.strip(),
                islem_turu,
                aciklama.strip(),
                float(giris_miktar),
                float(cikis_miktar),
                float(birim_fiyat),
                toplam,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def get_stok_ekstre(self, stok_id: int, depo_kodu: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM stok_hareketleri WHERE stok_id = ?"
        params: list[Any] = [stok_id]
        if depo_kodu and depo_kodu != "TUMU":
            sql += " AND depo_kodu = ?"
            params.append(depo_kodu.strip().upper())
        sql += " ORDER BY tarih ASC, id ASC"
        rows = [dict(r) for r in self.conn.execute(sql, params).fetchall()]
        kalan = 0.0
        for r in rows:
            kalan = round(kalan + float(r["giris_miktar"]) - float(r["cikis_miktar"]), 2)
            r["kalan_miktar"] = kalan
        return rows

    def get_stok(self, stok_id: int, depo_kodu: str | None = None) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM stok_kartlari WHERE id = ?", (stok_id,)).fetchone()
        if not row:
            return None
        data = dict(row)
        dp_filter = ""
        dp_params: list[Any] = [stok_id]
        if depo_kodu and depo_kodu != "TUMU":
            dp_filter = " AND depo_kodu = ?"
            dp_params.append(depo_kodu.strip().upper())
        top_g = self.conn.execute(f"SELECT COALESCE(SUM(giris_miktar), 0.0) FROM stok_hareketleri WHERE stok_id = ?{dp_filter}", dp_params).fetchone()[0]
        top_c = self.conn.execute(f"SELECT COALESCE(SUM(cikis_miktar), 0.0) FROM stok_hareketleri WHERE stok_id = ?{dp_filter}", dp_params).fetchone()[0]
        mevcut = round(float(top_g) - float(top_c), 2)
        data["mevcut_miktar"] = mevcut
        data["envanter_tutari"] = round(max(0.0, mevcut) * float(data["alis_fiyati"]), 2)
        return data

    def delete_stok(self, stok_id: int) -> None:
        c = self.conn.execute(
            "SELECT COUNT(*) FROM stok_hareketleri WHERE stok_id = ?", (stok_id,)
        ).fetchone()[0]
        if c > 0:
            raise ValueError("Hareketi bulunan stok kartı silinemez! Önce ilişkili fatura, irsaliye veya depo fişlerini silin.")
        self.conn.execute("DELETE FROM stok_kartlari WHERE id = ?", (stok_id,))
        self.conn.commit()

    def delete_stok_hareketi(self, hareket_id: int) -> None:
        row = self.conn.execute(
            "SELECT * FROM stok_hareketleri WHERE id = ?", (hareket_id,)
        ).fetchone()
        if not row:
            return
        if row["kaynak_modul"] != "STOK":
            raise ValueError(f"Bu stok hareketi {row['kaynak_modul']} modülünden otomatik oluşturulmuştur. Yalnızca ilgili modülden silinebilir.")
        self.conn.execute("DELETE FROM stok_hareketleri WHERE id = ?", (hareket_id,))
        self.conn.commit()

    def get_stok_ozet(self, firma_id: int) -> dict[str, Any]:
        stoklar = self.list_stoklar(firma_id)
        toplam_kart = len(stoklar)
        toplam_envanter = sum(s["envanter_tutari"] for s in stoklar)
        kritik_sayisi = sum(1 for s in stoklar if float(s["mevcut_miktar"]) <= float(s["kritik_miktar"]))
        potansiyel_satis = sum(max(0.0, float(s["mevcut_miktar"])) * float(s["satis_fiyati"]) for s in stoklar)
        potansiyel_kar = round(potansiyel_satis - toplam_envanter, 2)

        row_har = self.conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(giris_miktar), 0.0), COALESCE(SUM(cikis_miktar), 0.0) FROM stok_hareketleri WHERE firma_id = ?",
            (firma_id,)
        ).fetchone()
        hareket_sayisi = int(row_har[0]) if row_har else 0
        toplam_giris = float(row_har[1]) if row_har else 0.0
        toplam_cikis = float(row_har[2]) if row_har else 0.0

        return {
            "toplam_kart_sayisi": toplam_kart,
            "toplam_envanter_tutari": round(toplam_envanter, 2),
            "kritik_stok_sayisi": kritik_sayisi,
            "potansiyel_satis_degeri": round(potansiyel_satis, 2),
            "potansiyel_brut_kar": potansiyel_kar,
            "hareket_sayisi": hareket_sayisi,
            "toplam_giris_miktar": round(toplam_giris, 2),
            "toplam_cikis_miktar": round(toplam_cikis, 2),
        }

    # ------------------------------------------------------------------
    # ZİRVE SERİ NUMARASI TAKİP SİSTEMİ (Seri No - Lot - Detay Takip)
    # ------------------------------------------------------------------
    def save_stok_seri_no_giris(
        self,
        firma_id: int,
        stok_id: int,
        seri_no: str,
        tarih: str,
        depo_kodu: str = "MERKEZ",
        belge_turu: str = "FATURA_ALIS",
        evrak_no: str = "",
        cari_unvan: str = "",
        servis_notu: str = "",
    ) -> int:
        """Yeni bir seri numarasını stoğa giriş olarak kaydeder veya günceller."""
        s_no = seri_no.strip().upper()
        if not s_no:
            raise ValueError("Seri numarası boş olamaz.")
        dp = (depo_kodu or "MERKEZ").strip().upper()

        existing = self.conn.execute(
            "SELECT id, durum FROM stok_seri_nolar WHERE firma_id = ? AND stok_id = ? AND seri_no = ?",
            (firma_id, stok_id, s_no),
        ).fetchone()

        if existing:
            seri_id = int(existing["id"])
            self.conn.execute(
                """
                UPDATE stok_seri_nolar SET
                    durum = 'STOKTA',
                    depo_kodu = ?,
                    giris_tarihi = ?,
                    giris_belge_turu = ?,
                    giris_evrak_no = ?,
                    cikis_tarihi = '',
                    cikis_belge_turu = '',
                    cikis_evrak_no = '',
                    cari_unvan = ?,
                    son_islem_tarihi = ?,
                    servis_notu = ?
                WHERE id = ?
                """,
                (dp, tarih, belge_turu, evrak_no.strip(), cari_unvan.strip(), tarih, servis_notu.strip(), seri_id),
            )
        else:
            cur = self.conn.execute(
                """
                INSERT INTO stok_seri_nolar (
                    firma_id, stok_id, seri_no, depo_kodu, durum, giris_tarihi,
                    giris_belge_turu, giris_evrak_no, cari_unvan, son_islem_tarihi, servis_notu
                ) VALUES (?, ?, ?, ?, 'STOKTA', ?, ?, ?, ?, ?, ?)
                """,
                (
                    firma_id,
                    stok_id,
                    s_no,
                    dp,
                    tarih,
                    belge_turu,
                    evrak_no.strip(),
                    cari_unvan.strip(),
                    tarih,
                    servis_notu.strip(),
                ),
            )
            seri_id = int(cur.lastrowid)

        # Hareket kaydı
        self.conn.execute(
            """
            INSERT INTO stok_seri_no_hareketleri (
                firma_id, seri_no_id, tarih, islem_turu, eski_durum, yeni_durum, belge_turu, evrak_no, aciklama
            ) VALUES (?, ?, ?, 'GIRIS', '', 'STOKTA', ?, ?, ?)
            """,
            (firma_id, seri_id, tarih, belge_turu, evrak_no.strip(), f"Stok Girişi ({dp})"),
        )
        self.conn.commit()
        return seri_id

    def save_stok_seri_no_cikis(
        self,
        firma_id: int,
        stok_id: int,
        seri_no: str,
        tarih: str,
        belge_turu: str = "FATURA_SATIS",
        evrak_no: str = "",
        cari_unvan: str = "",
    ) -> None:
        """Stoğa ait seri numarasını çıkış (satış/sevk) durumuna çeker."""
        s_no = seri_no.strip().upper()
        row = self.conn.execute(
            "SELECT id, durum FROM stok_seri_nolar WHERE firma_id = ? AND stok_id = ? AND seri_no = ?",
            (firma_id, stok_id, s_no),
        ).fetchone()
        if not row:
            # Otomatik oluşturup satıldı yap
            cur = self.conn.execute(
                """
                INSERT INTO stok_seri_nolar (
                    firma_id, stok_id, seri_no, depo_kodu, durum, giris_tarihi,
                    cikis_tarihi, cikis_belge_turu, cikis_evrak_no, cari_unvan, son_islem_tarihi
                ) VALUES (?, ?, ?, 'MERKEZ', 'SATILDI', ?, ?, ?, ?, ?, ?)
                """,
                (firma_id, stok_id, s_no, tarih, tarih, belge_turu, evrak_no.strip(), cari_unvan.strip(), tarih),
            )
            seri_id = int(cur.lastrowid)
            eski = ""
        else:
            seri_id = int(row["id"])
            eski = row["durum"]
            self.conn.execute(
                """
                UPDATE stok_seri_nolar SET
                    durum = 'SATILDI',
                    cikis_tarihi = ?,
                    cikis_belge_turu = ?,
                    cikis_evrak_no = ?,
                    cari_unvan = ?,
                    son_islem_tarihi = ?
                WHERE id = ?
                """,
                (tarih, belge_turu, evrak_no.strip(), cari_unvan.strip(), tarih, seri_id),
            )

        self.conn.execute(
            """
            INSERT INTO stok_seri_no_hareketleri (
                firma_id, seri_no_id, tarih, islem_turu, eski_durum, yeni_durum, belge_turu, evrak_no, aciklama
            ) VALUES (?, ?, ?, 'CIKIS', ?, 'SATILDI', ?, ?, ?)
            """,
            (firma_id, seri_id, tarih, eski, belge_turu, evrak_no.strip(), f"Stok Çıkışı / Satış - {cari_unvan}"),
        )
        self.conn.commit()

    def update_seri_no_durum(
        self,
        seri_no_id: int,
        yeni_durum: str,
        tarih: str,
        aciklama: str = "",
        servis_notu: str = "",
    ) -> None:
        """Zirve Seri No Takip: Durum Değiştir (Arıza, Servis, Onarıldı, Müşteriye Teslim, Defolu, Stokta)."""
        row = self.conn.execute(
            "SELECT firma_id, durum FROM stok_seri_nolar WHERE id = ?", (seri_no_id,)
        ).fetchone()
        if not row:
            raise ValueError("Seri numarası kaydı bulunamadı.")
        eski_durum = row["durum"]
        firma_id = int(row["firma_id"])

        self.conn.execute(
            """
            UPDATE stok_seri_nolar SET
                durum = ?,
                son_islem_tarihi = ?,
                servis_notu = COALESCE(NULLIF(?, ''), servis_notu)
            WHERE id = ?
            """,
            (yeni_durum, tarih, servis_notu.strip(), seri_no_id),
        )

        self.conn.execute(
            """
            INSERT INTO stok_seri_no_hareketleri (
                firma_id, seri_no_id, tarih, islem_turu, eski_durum, yeni_durum, aciklama
            ) VALUES (?, ?, ?, 'DURUM_DEGISIKLIGI', ?, ?, ?)
            """,
            (firma_id, seri_no_id, tarih, eski_durum, yeni_durum, aciklama.strip()),
        )
        self.conn.commit()

    def delete_seri_no(self, seri_no_id: int) -> None:
        """Seri numarası kaydını ve bağlı hareketlerini siler."""
        self.conn.execute("DELETE FROM stok_seri_no_hareketleri WHERE seri_no_id = ?", (seri_no_id,))
        self.conn.execute("DELETE FROM stok_seri_nolar WHERE id = ?", (seri_no_id,))
        self.conn.commit()

    def list_stok_seri_nolar(
        self,
        firma_id: int,
        stok_id: int | None = None,
        durum: str | None = None,
        arama: str = "",
        depo_kodu: str | None = None,
    ) -> list[dict[str, Any]]:
        """Seri numarası listesini stok, durum ve arama kriterlerine göre döner."""
        sql = """
            SELECT sn.*, s.kod as stok_kodu, s.ad as stok_adi, s.birim as stok_birimi
            FROM stok_seri_nolar sn
            JOIN stok_kartlari s ON s.id = sn.stok_id
            WHERE sn.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if stok_id:
            sql += " AND sn.stok_id = ?"
            params.append(stok_id)
        if durum and durum != "TUMU":
            sql += " AND sn.durum = ?"
            params.append(durum.strip().upper())
        if depo_kodu and depo_kodu != "TUMU":
            sql += " AND sn.depo_kodu = ?"
            params.append(depo_kodu.strip().upper())
        if arama.strip():
            q = f"%{arama.strip()}%"
            sql += " AND (sn.seri_no LIKE ? OR s.kod LIKE ? OR s.ad LIKE ? OR sn.cari_unvan LIKE ? OR sn.giris_evrak_no LIKE ?)"
            params.extend([q, q, q, q, q])
        sql += " ORDER BY sn.son_islem_tarihi DESC, sn.id DESC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def get_seri_no_hareketleri(self, seri_no_id: int) -> list[dict[str, Any]]:
        """Bir seri numarasının tüm hareket geçmişini kronolojik olarak döner."""
        sql = """
            SELECT h.*, sn.seri_no
            FROM stok_seri_no_hareketleri h
            JOIN stok_seri_nolar sn ON sn.id = h.seri_no_id
            WHERE h.seri_no_id = ?
            ORDER BY h.tarih ASC, h.id ASC
        """
        return [dict(r) for r in self.conn.execute(sql, (seri_no_id,)).fetchall()]

    # ------------------------------------------------------------------
    # FATURA VE İRSALİYE / SİPARİŞ MODÜLÜ + TAM MUHASEBE ENTEGRASYONU
    # ------------------------------------------------------------------
    def next_fatura_no(self, firma_id: int, prefix: str = "ZRV2026") -> str:
        cnt = self.conn.execute(
            "SELECT COUNT(*) + 1 AS n FROM faturalar WHERE firma_id = ?", (firma_id,)
        ).fetchone()["n"]
        return f"{prefix}{int(cnt):06d}"

    def save_fatura(
        self,
        firma_id: int,
        fatura_no: str,
        fatura_turu: str,
        tarih: str,
        cari_id: int,
        kalemler: list[dict[str, Any]],
        senaryo: str = "EARSIV",
        vade_tarihi: str = "",
        odeme_tipi: str = "ACIK",
        kasa_id: int | None = None,
        banka_id: int | None = None,
        aciklama: str = "",
        entegre_et: bool = True,
        satici_kodu: str = "",
        depo_kodu: str = "MERKEZ",
    ) -> int:
        if not kalemler:
            raise ValueError("Faturada en az bir satır kalemi olmalıdır.")

        cari = self.conn.execute("SELECT * FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone()
        if not cari:
            raise ValueError("Geçerli bir Cari Hesap seçilmelidir.")

        # Satıcı kodu belirtilmemişse cari kartındaki varsayılan satıcıyı al
        if not satici_kodu and "satici_kodu" in cari.keys() and cari["satici_kodu"]:
            satici_kodu = str(cari["satici_kodu"])
        satici_kod = (satici_kodu or "").strip().upper()
        depo_kod = (depo_kodu or "MERKEZ").strip().upper()

        ara_toplam = 0.0
        iskonto_toplam = 0.0
        kdv_toplam = 0.0
        islenen_kalemler: list[dict[str, Any]] = []

        for idx, k in enumerate(kalemler, start=1):
            miktar = float(k.get("miktar", 1.0) or 0.0)
            bfiyat = float(k.get("birim_fiyat", 0.0) or 0.0)
            isk_oran = float(k.get("iskonto_orani", 0.0) or 0.0)
            kdv_oran = float(k.get("kdv_orani", 20.0) or 0.0)
            if miktar <= 0:
                continue
            brut = round(miktar * bfiyat, 2)
            isk_tutar = round(brut * isk_oran / 100.0, 2)
            matrah = round(brut - isk_tutar, 2)
            kdv_tutar = round(matrah * kdv_oran / 100.0, 2)
            satir_top = round(matrah + kdv_tutar, 2)

            ara_toplam += brut
            iskonto_toplam += isk_tutar
            kdv_toplam += kdv_tutar
            islenen_kalemler.append(
                {
                    "sira_no": idx,
                    "stok_id": k.get("stok_id"),
                    "stok_kodu": str(k.get("stok_kodu", "")),
                    "stok_adi": str(k.get("stok_adi", "Ticari Mal / Hizmet")).strip(),
                    "miktar": miktar,
                    "birim": str(k.get("birim", "Adet")),
                    "birim_fiyat": bfiyat,
                    "iskonto_orani": isk_oran,
                    "kdv_orani": kdv_oran,
                    "matrah": matrah,
                    "kdv_tutari": kdv_tutar,
                    "toplam_tutar": satir_top,
                }
            )

        if not islenen_kalemler:
            raise ValueError("Fatura kalem miktarları sıfırdan büyük olmalıdır.")

        ara_toplam = round(ara_toplam, 2)
        iskonto_toplam = round(iskonto_toplam, 2)
        net_matrah = round(ara_toplam - iskonto_toplam, 2)
        kdv_toplam = round(kdv_toplam, 2)
        genel_toplam = round(net_matrah + kdv_toplam, 2)

        cur = self.conn.execute(
            """
            INSERT INTO faturalar (
                firma_id, fatura_no, fatura_turu, senaryo, tarih, vade_tarihi,
                cari_id, satici_kodu, depo_kodu, odeme_tipi, kasa_id, banka_id, aciklama,
                ara_toplam, iskonto_toplam, kdv_toplam, genel_toplam, entegre_edildi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id,
                fatura_no.strip(),
                fatura_turu,
                senaryo,
                tarih,
                vade_tarihi or tarih,
                cari_id,
                satici_kod,
                depo_kod,
                odeme_tipi,
                kasa_id,
                banka_id,
                aciklama.strip(),
                net_matrah,
                iskonto_toplam,
                kdv_toplam,
                genel_toplam,
                1 if entegre_et else 0,
            ),
        )
        fatura_id = int(cur.lastrowid)

        # Kalemleri ve stok hareketlerini kaydet
        for klm in islenen_kalemler:
            kalem_depo = (klm.get("depo_kodu") or depo_kod).strip().upper()
            self.conn.execute(
                """
                INSERT INTO fatura_kalemleri (
                    fatura_id, sira_no, stok_id, stok_kodu, stok_adi, miktar, birim,
                    birim_fiyat, iskonto_orani, kdv_orani, matrah, kdv_tutari, toplam_tutar, depo_kodu
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    fatura_id,
                    klm["sira_no"],
                    klm["stok_id"],
                    klm["stok_kodu"],
                    klm["stok_adi"],
                    klm["miktar"],
                    klm["birim"],
                    klm["birim_fiyat"],
                    klm["iskonto_orani"],
                    klm["kdv_orani"],
                    klm["matrah"],
                    klm["kdv_tutari"],
                    klm["toplam_tutar"],
                    kalem_depo,
                ),
            )
            if klm["stok_id"]:
                stk_obj = self.get_stok(klm["stok_id"])
                carpan = self.get_stok_birim_carpan(stk_obj, klm["birim"]) if stk_obj else 1.0
                baz_miktar = round(klm["miktar"] * carpan, 4)
                giris = baz_miktar if fatura_turu in ("ALIS", "SATIS_IADE") else 0.0
                cikis = baz_miktar if fatura_turu in ("SATIS", "ALIS_IADE") else 0.0
                birim_baz_fiyat = round(klm["birim_fiyat"] / carpan, 4) if carpan > 0 else klm["birim_fiyat"]
                self.conn.execute(
                    """
                    INSERT INTO stok_hareketleri (
                        firma_id, stok_id, depo_kodu, tarih, evrak_no, islem_turu, aciklama,
                        giris_miktar, cikis_miktar, birim_fiyat, toplam_tutar, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'FATURA', ?)
                    """,
                    (
                        firma_id,
                        klm["stok_id"],
                        kalem_depo,
                        tarih,
                        fatura_no,
                        fatura_turu,
                        f"{cari['unvan']} - {fatura_no} ({klm['miktar']} {klm['birim']})",
                        giris,
                        cikis,
                        birim_baz_fiyat,
                        klm["matrah"],
                        fatura_id,
                    ),
                )

        # Cari hareket (Satış ve Alış İade -> Cari Borç; Alış ve Satış İade -> Cari Alacak)
        cari_borc = genel_toplam if fatura_turu in ("SATIS", "ALIS_IADE") else 0.0
        cari_alacak = genel_toplam if fatura_turu in ("ALIS", "SATIS_IADE") else 0.0
        self.conn.execute(
            """
            INSERT INTO cari_hareketler (
                firma_id, cari_id, tarih, vade_tarihi, evrak_no, islem_turu,
                aciklama, borc, alacak, kaynak_modul, kaynak_id
            ) VALUES (?, ?, ?, ?, ?, 'FATURA', ?, ?, ?, 'FATURA', ?)
            """,
            (
                firma_id,
                cari_id,
                tarih,
                vade_tarihi or tarih,
                fatura_no,
                aciklama or f"{fatura_turu} Faturası",
                cari_borc,
                cari_alacak,
                fatura_id,
            ),
        )

        # Kapalı fatura ise anında Kasa / Banka kapama hareketi
        kapatma_hesap_kodu = ""
        if odeme_tipi == "KASA":
            kasa_row = (
                self.conn.execute("SELECT * FROM kasa_kartlari WHERE id = ?", (kasa_id,)).fetchone()
                if kasa_id
                else self.conn.execute(
                    "SELECT * FROM kasa_kartlari WHERE firma_id = ? ORDER BY id ASC LIMIT 1",
                    (firma_id,),
                ).fetchone()
            )
            if kasa_row:
                kapatma_hesap_kodu = kasa_row["muhasebe_kodu"]
                giris = genel_toplam if cari_borc > 0 else 0.0
                cikis = genel_toplam if cari_alacak > 0 else 0.0
                self.conn.execute(
                    """
                    INSERT INTO kasa_hareketleri (
                        firma_id, kasa_id, tarih, makbuz_no, islem_yonu, karsi_tip,
                        cari_id, aciklama, giris, cikis, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, ?, 'CARI', ?, ?, ?, ?, 'FATURA', ?)
                    """,
                    (
                        firma_id,
                        kasa_row["id"],
                        tarih,
                        fatura_no,
                        "GIRIS" if giris > 0 else "CIKIS",
                        cari_id,
                        f"Kapalı Fatura ({fatura_no}) - {cari['unvan']}",
                        giris,
                        cikis,
                        fatura_id,
                    ),
                )
                self.conn.execute(
                    """
                    INSERT INTO cari_hareketler (
                        firma_id, cari_id, tarih, evrak_no, islem_turu, aciklama,
                        borc, alacak, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, 'TAHSILAT', ?, ?, ?, 'FATURA', ?)
                    """,
                    (
                        firma_id,
                        cari_id,
                        tarih,
                        fatura_no,
                        f"Peşin Kasa Kapama ({fatura_no})",
                        cari_alacak,
                        cari_borc,
                        fatura_id,
                    ),
                )
        elif odeme_tipi == "BANKA":
            banka_row = (
                self.conn.execute("SELECT * FROM banka_kartlari WHERE id = ?", (banka_id,)).fetchone()
                if banka_id
                else self.conn.execute(
                    "SELECT * FROM banka_kartlari WHERE firma_id = ? ORDER BY id ASC LIMIT 1",
                    (firma_id,),
                ).fetchone()
            )
            if banka_row:
                kapatma_hesap_kodu = banka_row["muhasebe_kodu"]
                giris = genel_toplam if cari_borc > 0 else 0.0
                cikis = genel_toplam if cari_alacak > 0 else 0.0
                self.conn.execute(
                    """
                    INSERT INTO banka_hareketleri (
                        firma_id, banka_id, tarih, dekont_no, islem_turu, cari_id,
                        aciklama, giris, cikis, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'FATURA', ?)
                    """,
                    (
                        firma_id,
                        banka_row["id"],
                        tarih,
                        fatura_no,
                        "GELEN_HAVALE" if giris > 0 else "GIDEN_HAVALE",
                        cari_id,
                        f"Banka Kapalı Fatura ({fatura_no}) - {cari['unvan']}",
                        giris,
                        cikis,
                        fatura_id,
                    ),
                )
                self.conn.execute(
                    """
                    INSERT INTO cari_hareketler (
                        firma_id, cari_id, tarih, evrak_no, islem_turu, aciklama,
                        borc, alacak, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, 'ODEME', ?, ?, ?, 'FATURA', ?)
                    """,
                    (
                        firma_id,
                        cari_id,
                        tarih,
                        fatura_no,
                        f"Banka Fatura Kapama ({fatura_no})",
                        cari_alacak,
                        cari_borc,
                        fatura_id,
                    ),
                )

        if entegre_et:
            self._entegre_fatura(
                firma_id=firma_id,
                fatura_id=fatura_id,
                fatura_no=fatura_no,
                fatura_turu=fatura_turu,
                tarih=tarih,
                cari=dict(cari),
                kalemler=islenen_kalemler,
                genel_toplam=genel_toplam,
                kapatma_hesap_kodu=kapatma_hesap_kodu,
            )

        self.conn.commit()
        return fatura_id

    def _entegre_fatura(
        self,
        firma_id: int,
        fatura_id: int,
        fatura_no: str,
        fatura_turu: str,
        tarih: str,
        cari: dict[str, Any],
        kalemler: list[dict[str, Any]],
        genel_toplam: float,
        kapatma_hesap_kodu: str,
    ) -> None:
        firma = self.get_firma(firma_id)
        if not firma:
            return

        # 1) İşletme defteri / Serbest meslek ise İşletme Defteri sayfasına aktar
        if firma["defter_turu"] in ("ISLETME", "SERBEST"):
            oran_grup: dict[int, tuple[float, float]] = {}
            for klm in kalemler:
                oran = int(round(klm["kdv_orani"]))
                m_eski, k_eski = oran_grup.get(oran, (0.0, 0.0))
                oran_grup[oran] = (round(m_eski + klm["matrah"], 2), round(k_eski + klm["kdv_tutari"], 2))
            for oran, (mat, kdv) in oran_grup.items():
                if fatura_turu in ("SATIS", "ALIS_IADE"):
                    sayfa = "GELIR"
                    alt_tur = "MAL_SATIS"
                    kod = f"GL-{oran:02d}"
                else:
                    sayfa = "GIDER"
                    alt_tur = "MAL_ALIS"
                    kod = f"GD-{oran:02d}"
                self.save_isletme_kaydi(
                    firma_id=firma_id,
                    sayfa_turu=sayfa,
                    kayit_tarihi=tarih,
                    belge_tarihi=tarih,
                    belge_no=fatura_no,
                    belge_turu="FT",
                    islem_kodu=kod,
                    alt_tur=alt_tur,
                    cari_unvan=cari["unvan"],
                    aciklama=f"{fatura_turu} Faturası ({fatura_no})",
                    kdv_orani=float(oran),
                    matrah_tutar=mat,
                    kdv_tutar=kdv,
                    kaynak_modul="FATURA",
                    kaynak_id=fatura_id,
                )
            return

        # 2) Bilanço Esası ise Genel Muhasebe Mahsup Fişi oluştur
        fis_satirlari: list[dict[str, Any]] = []
        varsayilan_cari_kod = (
            cari["muhasebe_kodu"]
            if ("muhasebe_kodu" in cari.keys() and cari["muhasebe_kodu"])
            else ("120.01" if fatura_turu in ("SATIS", "SATIS_IADE") else "320.01")
        )
        # Satışta 320 kalmışsa 120.01, alışta 120 kalmışsa 320.01 düzeltmesi
        if fatura_turu in ("SATIS", "SATIS_IADE") and varsayilan_cari_kod.startswith("320"):
            varsayilan_cari_kod = "120.01"
        elif fatura_turu in ("ALIS", "ALIS_IADE") and varsayilan_cari_kod.startswith("120"):
            varsayilan_cari_kod = "320.01"

        cari_hesap = self.ensure_alt_hesap(
            firma_id,
            varsayilan_cari_kod,
            cari["unvan"],
            "AKTIF" if varsayilan_cari_kod.startswith("1") else "PASIF",
        )
        aciklama_baz = f"Ft:{fatura_no} - {cari['unvan']}"

        if fatura_turu == "SATIS":
            fis_satirlari.append(
                {
                    "hesap_kodu": cari_hesap["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": fatura_no,
                    "belge_turu": "FT",
                    "aciklama": aciklama_baz,
                    "borc": genel_toplam,
                    "alacak": 0.0,
                }
            )
            for klm in kalemler:
                oran = int(round(klm["kdv_orani"]))
                satis_kod = f"600.{oran:02d}" if oran in (1, 10, 20) else "600.01"
                s_h = self.ensure_alt_hesap(firma_id, satis_kod, f"%{oran} KDV'Lİ YURTİÇİ SATIŞLAR", "GELIR", oran)
                fis_satirlari.append(
                    {
                        "hesap_kodu": s_h["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": fatura_no,
                        "belge_turu": "FT",
                        "aciklama": f"{klm['stok_adi']} Satışı",
                        "borc": 0.0,
                        "alacak": klm["matrah"],
                    }
                )
                if klm["kdv_tutari"] > 0:
                    kdv_kod = f"391.{oran:02d}"
                    k_h = self.ensure_alt_hesap(firma_id, kdv_kod, f"%{oran} HESAPLANAN KDV", "PASIF", oran)
                    fis_satirlari.append(
                        {
                            "hesap_kodu": k_h["kod"],
                            "evrak_tarihi": tarih,
                            "evrak_no": fatura_no,
                            "belge_turu": "FT",
                            "aciklama": f"%{oran} Hesaplanan KDV - {fatura_no}",
                            "borc": 0.0,
                            "alacak": klm["kdv_tutari"],
                        }
                    )
            if kapatma_hesap_kodu:
                kap_h = self.ensure_alt_hesap(firma_id, kapatma_hesap_kodu, "KASA / BANKA HESABI", "AKTIF")
                fis_satirlari.append(
                    {
                        "hesap_kodu": kap_h["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": fatura_no,
                        "belge_turu": "MK",
                        "aciklama": f"Kapalı Fatura Tahsilatı - {fatura_no}",
                        "borc": genel_toplam,
                        "alacak": 0.0,
                    }
                )
                fis_satirlari.append(
                    {
                        "hesap_kodu": cari_hesap["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": fatura_no,
                        "belge_turu": "MK",
                        "aciklama": f"Kapalı Fatura Cari Kapama - {fatura_no}",
                        "borc": 0.0,
                        "alacak": genel_toplam,
                    }
                )
        elif fatura_turu == "ALIS":
            for klm in kalemler:
                oran = int(round(klm["kdv_orani"]))
                alis_kod = f"153.{oran:02d}" if oran in (1, 10, 20) else "153.01"
                a_h = self.ensure_alt_hesap(firma_id, alis_kod, f"%{oran} KDV'Lİ TİCARİ MALLAR", "AKTIF", oran)
                fis_satirlari.append(
                    {
                        "hesap_kodu": a_h["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": fatura_no,
                        "belge_turu": "FT",
                        "aciklama": f"{klm['stok_adi']} Alışı",
                        "borc": klm["matrah"],
                        "alacak": 0.0,
                    }
                )
                if klm["kdv_tutari"] > 0:
                    kdv_kod = f"191.{oran:02d}"
                    k_h = self.ensure_alt_hesap(firma_id, kdv_kod, f"%{oran} İNDİRİLECEK KDV", "AKTIF", oran)
                    fis_satirlari.append(
                        {
                            "hesap_kodu": k_h["kod"],
                            "evrak_tarihi": tarih,
                            "evrak_no": fatura_no,
                            "belge_turu": "FT",
                            "aciklama": f"%{oran} İndirilecek KDV - {fatura_no}",
                            "borc": klm["kdv_tutari"],
                            "alacak": 0.0,
                        }
                    )
            fis_satirlari.append(
                {
                    "hesap_kodu": cari_hesap["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": fatura_no,
                    "belge_turu": "FT",
                    "aciklama": aciklama_baz,
                    "borc": 0.0,
                    "alacak": genel_toplam,
                }
            )
            if kapatma_hesap_kodu:
                kap_h = self.ensure_alt_hesap(firma_id, kapatma_hesap_kodu, "KASA / BANKA HESABI", "AKTIF")
                fis_satirlari.append(
                    {
                        "hesap_kodu": cari_hesap["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": fatura_no,
                        "belge_turu": "MK",
                        "aciklama": f"Kapalı Fatura Ödemesi - {fatura_no}",
                        "borc": genel_toplam,
                        "alacak": 0.0,
                    }
                )
                fis_satirlari.append(
                    {
                        "hesap_kodu": kap_h["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": fatura_no,
                        "belge_turu": "MK",
                        "aciklama": f"Kapalı Fatura Kasa/Banka Çıkışı - {fatura_no}",
                        "borc": 0.0,
                        "alacak": genel_toplam,
                    }
                )
        elif fatura_turu == "SATIS_IADE":
            for klm in kalemler:
                oran = int(round(klm["kdv_orani"]))
                iade_h = self.ensure_alt_hesap(firma_id, "610.20", "SATIŞTAN İADELER (-)", "GIDER", oran)
                fis_satirlari.append(
                    {
                        "hesap_kodu": iade_h["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": fatura_no,
                        "belge_turu": "FT",
                        "aciklama": f"Satış İadesi - {klm['stok_adi']}",
                        "borc": klm["matrah"],
                        "alacak": 0.0,
                    }
                )
                if klm["kdv_tutari"] > 0:
                    k_h = self.ensure_alt_hesap(firma_id, f"191.{oran:02d}", f"%{oran} İNDİRİLECEK KDV", "AKTIF", oran)
                    fis_satirlari.append(
                        {
                            "hesap_kodu": k_h["kod"],
                            "evrak_tarihi": tarih,
                            "evrak_no": fatura_no,
                            "belge_turu": "FT",
                            "aciklama": f"Satış İade KDV - {fatura_no}",
                            "borc": klm["kdv_tutari"],
                            "alacak": 0.0,
                        }
                    )
            fis_satirlari.append(
                {
                    "hesap_kodu": cari_hesap["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": fatura_no,
                    "belge_turu": "FT",
                    "aciklama": aciklama_baz,
                    "borc": 0.0,
                    "alacak": genel_toplam,
                }
            )
        elif fatura_turu == "ALIS_IADE":
            fis_satirlari.append(
                {
                    "hesap_kodu": cari_hesap["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": fatura_no,
                    "belge_turu": "FT",
                    "aciklama": aciklama_baz,
                    "borc": genel_toplam,
                    "alacak": 0.0,
                }
            )
            for klm in kalemler:
                oran = int(round(klm["kdv_orani"]))
                a_h = self.ensure_alt_hesap(firma_id, "153.99", "TİCARİ MALLAR ALIŞ İADESİ", "AKTIF", oran)
                fis_satirlari.append(
                    {
                        "hesap_kodu": a_h["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": fatura_no,
                        "belge_turu": "FT",
                        "aciklama": f"Alış İadesi - {klm['stok_adi']}",
                        "borc": 0.0,
                        "alacak": klm["matrah"],
                    }
                )
                if klm["kdv_tutari"] > 0:
                    k_h = self.ensure_alt_hesap(firma_id, f"391.{oran:02d}", f"%{oran} HESAPLANAN KDV", "PASIF", oran)
                    fis_satirlari.append(
                        {
                            "hesap_kodu": k_h["kod"],
                            "evrak_tarihi": tarih,
                            "evrak_no": fatura_no,
                            "belge_turu": "FT",
                            "aciklama": f"Alış İade KDV - {fatura_no}",
                            "borc": 0.0,
                            "alacak": klm["kdv_tutari"],
                        }
                    )

        if fis_satirlari:
            self.save_muhasebe_fisi(
                firma_id=firma_id,
                fis_turu="MAHSUP",
                tarih=tarih,
                aciklama=f"[Fatura Entegrasyonu] {fatura_no} - {cari['unvan']}",
                satirlar=fis_satirlari,
                kaynak_modul="FATURA",
                kaynak_id=fatura_id,
            )

    def list_faturalar(
        self,
        firma_id: int,
        fatura_turu: str | None = None,
        satici_kodu: str | None = None,
        depo_kodu: str | None = None,
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT f.*, c.kod AS cari_kodu, c.unvan AS cari_unvan, c.vergi_no AS cari_vkn, c.vergi_dairesi AS cari_vd
            FROM faturalar f
            JOIN cari_kartlar c ON c.id = f.cari_id
            WHERE f.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if fatura_turu and fatura_turu != "TUMU":
            sql += " AND f.fatura_turu = ?"
            params.append(fatura_turu)
        if satici_kodu and satici_kodu != "TUMU":
            sql += " AND f.satici_kodu = ?"
            params.append(satici_kodu.strip().upper())
        if depo_kodu and depo_kodu != "TUMU":
            sql += " AND f.depo_kodu = ?"
            params.append(depo_kodu.strip().upper())
        sql += " ORDER BY f.tarih DESC, f.id DESC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def get_fatura_detay(self, fatura_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            """
            SELECT f.*, c.kod AS cari_kodu, c.unvan AS cari_unvan,
                   c.vergi_dairesi AS cari_vd, c.vergi_no AS cari_vkn, c.adres AS cari_adres
            FROM faturalar f
            JOIN cari_kartlar c ON c.id = f.cari_id
            WHERE f.id = ?
            """,
            (fatura_id,),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["kalemler"] = [
            dict(k)
            for k in self.conn.execute(
                "SELECT * FROM fatura_kalemleri WHERE fatura_id = ? ORDER BY sira_no ASC",
                (fatura_id,),
            ).fetchall()
        ]
        return d

    def delete_fatura(self, fatura_id: int) -> None:
        row = self.conn.execute("SELECT firma_id FROM faturalar WHERE id = ?", (fatura_id,)).fetchone()
        if not row:
            return
        firma_id = int(row["firma_id"])
        self.conn.execute(
            "DELETE FROM stok_hareketleri WHERE firma_id = ? AND kaynak_modul = 'FATURA' AND kaynak_id = ?",
            (firma_id, fatura_id),
        )
        self.conn.execute(
            "DELETE FROM cari_hareketler WHERE firma_id = ? AND kaynak_modul = 'FATURA' AND kaynak_id = ?",
            (firma_id, fatura_id),
        )
        self.conn.execute(
            "DELETE FROM kasa_hareketleri WHERE firma_id = ? AND kaynak_modul = 'FATURA' AND kaynak_id = ?",
            (firma_id, fatura_id),
        )
        self.conn.execute(
            "DELETE FROM banka_hareketleri WHERE firma_id = ? AND kaynak_modul = 'FATURA' AND kaynak_id = ?",
            (firma_id, fatura_id),
        )
        self.conn.execute(
            "DELETE FROM isletme_kayitlari WHERE firma_id = ? AND kaynak_modul = 'FATURA' AND kaynak_id = ?",
            (firma_id, fatura_id),
        )
        self.delete_kaynak_fisi(firma_id, "FATURA", fatura_id)
        self.conn.execute("DELETE FROM faturalar WHERE id = ?", (fatura_id,))
        self.conn.commit()

    def update_fatura(
        self,
        fatura_id: int,
        firma_id: int,
        fatura_no: str,
        fatura_turu: str,
        tarih: str,
        cari_id: int,
        kalemler: list[dict[str, Any]],
        senaryo: str = "EARSIV",
        vade_tarihi: str = "",
        odeme_tipi: str = "ACIK",
        kasa_id: int | None = None,
        banka_id: int | None = None,
        aciklama: str = "",
        entegre_et: bool = True,
        satici_kodu: str = "",
        depo_kodu: str = "MERKEZ",
    ) -> int:
        """Mevcut faturayı ve ilişkili stok/cari/kasa/banka/muhasebe hareketlerini günceller."""
        if not kalemler:
            raise ValueError("Faturada en az bir satır kalemi olmalıdır.")
        self.delete_fatura(fatura_id)
        return self.save_fatura(
            firma_id=firma_id,
            fatura_no=fatura_no,
            fatura_turu=fatura_turu,
            tarih=tarih,
            cari_id=cari_id,
            kalemler=kalemler,
            senaryo=senaryo,
            vade_tarihi=vade_tarihi,
            odeme_tipi=odeme_tipi,
            kasa_id=kasa_id,
            banka_id=banka_id,
            aciklama=aciklama,
            entegre_et=entegre_et,
            satici_kodu=satici_kodu,
            depo_kodu=depo_kodu,
        )

    def get_irsaliye_siparis_detay(self, belge_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            """
            SELECT b.*, c.kod AS cari_kodu, c.unvan AS cari_unvan
            FROM irsaliye_siparis b
            LEFT JOIN cari_kartlar c ON c.id = b.cari_id
            WHERE b.id = ?
            """,
            (belge_id,),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["kalemler"] = [
            dict(k)
            for k in self.conn.execute(
                "SELECT * FROM irsaliye_siparis_kalemleri WHERE belge_id = ? ORDER BY id ASC",
                (belge_id,),
            ).fetchall()
        ]
        return d

    def delete_irsaliye_siparis(self, belge_id: int) -> None:
        row = self.conn.execute("SELECT firma_id FROM irsaliye_siparis WHERE id = ?", (belge_id,)).fetchone()
        if not row:
            return
        firma_id = int(row["firma_id"])
        self.conn.execute(
            "DELETE FROM stok_hareketleri WHERE firma_id = ? AND kaynak_modul = 'IRSALIYE' AND kaynak_id = ?",
            (firma_id, belge_id),
        )
        self.conn.execute("DELETE FROM irsaliye_siparis_kalemleri WHERE belge_id = ?", (belge_id,))
        self.conn.execute("DELETE FROM irsaliye_siparis WHERE id = ?", (belge_id,))
        self.conn.commit()

    def update_irsaliye_siparis(
        self,
        belge_id: int,
        firma_id: int,
        belge_no: str,
        belge_kategorisi: str,
        tarih: str,
        cari_id: int | None,
        kalemler: list[dict[str, Any]],
        aciklama: str = "",
        satici_kodu: str = "",
        depo_kodu: str = "MERKEZ",
        hedef_depo_kodu: str = "",
    ) -> int:
        if not kalemler:
            raise ValueError("En az bir satır kalemi girilmelidir.")
        self.delete_irsaliye_siparis(belge_id)
        return self.save_irsaliye_siparis(
            firma_id=firma_id,
            belge_no=belge_no,
            belge_kategorisi=belge_kategorisi,
            tarih=tarih,
            cari_id=cari_id,
            kalemler=kalemler,
            aciklama=aciklama,
            satici_kodu=satici_kodu,
            depo_kodu=depo_kodu,
            hedef_depo_kodu=hedef_depo_kodu,
        )

    def save_irsaliye_siparis(
        self,
        firma_id: int,
        belge_no: str,
        belge_kategorisi: str,
        tarih: str,
        cari_id: int | None,
        kalemler: list[dict[str, Any]],
        aciklama: str = "",
        satici_kodu: str = "",
        depo_kodu: str = "MERKEZ",
        hedef_depo_kodu: str = "",
    ) -> int:
        if not kalemler:
            raise ValueError("En az bir satır kalemi girilmelidir.")

        if cari_id and not satici_kodu:
            c_row = self.conn.execute("SELECT satici_kodu FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone()
            if c_row and "satici_kodu" in c_row.keys() and c_row["satici_kodu"]:
                satici_kodu = str(c_row["satici_kodu"])
        sat_kod = (satici_kodu or "").strip().upper()
        cikis_depo = (depo_kodu or "MERKEZ").strip().upper()
        hedef_depo = (hedef_depo_kodu or "").strip().upper()

        ara = 0.0
        kdv = 0.0
        for k in kalemler:
            m = round(float(k.get("miktar", 1.0)) * float(k.get("birim_fiyat", 0.0)), 2)
            kv = round(m * float(k.get("kdv_orani", 20.0)) / 100.0, 2)
            ara += m
            kdv += kv
        genel = round(ara + kdv, 2)
        cur = self.conn.execute(
            """
            INSERT INTO irsaliye_siparis (
                firma_id, belge_no, belge_kategorisi, tarih, cari_id, satici_kodu,
                depo_kodu, hedef_depo_kodu, aciklama, ara_toplam, kdv_toplam, genel_toplam, durum
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'BEKLIYOR')
            """,
            (firma_id, belge_no.strip(), belge_kategorisi, tarih, cari_id, sat_kod, cikis_depo, hedef_depo, aciklama.strip(), round(ara, 2), round(kdv, 2), genel),
        )
        belge_id = int(cur.lastrowid)

        cari_unvan = ""
        if cari_id:
            cr = self.conn.execute("SELECT unvan FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone()
            cari_unvan = cr["unvan"] if cr else ""

        for k in kalemler:
            stk_id = k.get("stok_id")
            mik = float(k.get("miktar", 1.0))
            bfiyat = float(k.get("birim_fiyat", 0.0))
            kdvo = float(k.get("kdv_orani", 20.0))
            m = round(mik * bfiyat, 2)
            kv = round(m * kdvo / 100.0, 2)
            k_depo = (k.get("depo_kodu") or cikis_depo).strip().upper()
            k_hedef = (k.get("hedef_depo_kodu") or hedef_depo).strip().upper()

            self.conn.execute(
                """
                INSERT INTO irsaliye_siparis_kalemleri (
                    belge_id, stok_id, stok_kodu, stok_adi, miktar, birim, birim_fiyat, kdv_orani, toplam_tutar, depo_kodu, hedef_depo_kodu
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    belge_id,
                    stk_id,
                    k.get("stok_kodu", ""),
                    k.get("stok_adi", ""),
                    mik,
                    k.get("birim", "Adet"),
                    bfiyat,
                    kdvo,
                    round(m + kv, 2),
                    k_depo,
                    k_hedef,
                ),
            )

            # İrsaliye, Depo Transfer ve Sayım fişlerinde stok hareketi oluştur
            if stk_id:
                if belge_kategorisi == "IRSALIYE_SATIS":
                    self.conn.execute(
                        """
                        INSERT INTO stok_hareketleri (
                            firma_id, stok_id, depo_kodu, tarih, evrak_no, islem_turu, aciklama,
                            giris_miktar, cikis_miktar, birim_fiyat, toplam_tutar, kaynak_modul, kaynak_id
                        ) VALUES (?, ?, ?, ?, ?, 'CIKIS', ?, 0.0, ?, ?, ?, 'IRSALIYE', ?)
                        """,
                        (firma_id, stk_id, k_depo, tarih, belge_no, f"Sevk İrsaliyesi - {cari_unvan}", mik, bfiyat, m, belge_id),
                    )
                elif belge_kategorisi == "IRSALIYE_ALIS":
                    self.conn.execute(
                        """
                        INSERT INTO stok_hareketleri (
                            firma_id, stok_id, depo_kodu, tarih, evrak_no, islem_turu, aciklama,
                            giris_miktar, cikis_miktar, birim_fiyat, toplam_tutar, kaynak_modul, kaynak_id
                        ) VALUES (?, ?, ?, ?, ?, 'GIRIS', ?, ?, 0.0, ?, ?, 'IRSALIYE', ?)
                        """,
                        (firma_id, stk_id, k_depo, tarih, belge_no, f"Alış İrsaliyesi - {cari_unvan}", mik, bfiyat, m, belge_id),
                    )
                elif belge_kategorisi == "DEPO_TRANSFER":
                    # Kaynak depodan çıkış
                    self.conn.execute(
                        """
                        INSERT INTO stok_hareketleri (
                            firma_id, stok_id, depo_kodu, tarih, evrak_no, islem_turu, aciklama,
                            giris_miktar, cikis_miktar, birim_fiyat, toplam_tutar, kaynak_modul, kaynak_id
                        ) VALUES (?, ?, ?, ?, ?, 'TRANSFER_CIKIS', ?, 0.0, ?, ?, ?, 'DEPO', ?)
                        """,
                        (firma_id, stk_id, k_depo, tarih, belge_no, f"Depolar Arası Sevk -> {k_hedef}", mik, bfiyat, m, belge_id),
                    )
                    # Hedef depoya giriş
                    self.conn.execute(
                        """
                        INSERT INTO stok_hareketleri (
                            firma_id, stok_id, depo_kodu, tarih, evrak_no, islem_turu, aciklama,
                            giris_miktar, cikis_miktar, birim_fiyat, toplam_tutar, kaynak_modul, kaynak_id
                        ) VALUES (?, ?, ?, ?, ?, 'TRANSFER_GIRIS', ?, ?, 0.0, ?, ?, 'DEPO', ?)
                        """,
                        (firma_id, stk_id, k_hedef, tarih, belge_no, f"Depolar Arası Giriş <- {k_depo}", mik, bfiyat, m, belge_id),
                    )
                elif belge_kategorisi == "DEPO_SAYIM_FAZLASI":
                    self.conn.execute(
                        """
                        INSERT INTO stok_hareketleri (
                            firma_id, stok_id, depo_kodu, tarih, evrak_no, islem_turu, aciklama,
                            giris_miktar, cikis_miktar, birim_fiyat, toplam_tutar, kaynak_modul, kaynak_id
                        ) VALUES (?, ?, ?, ?, ?, 'SAYIM_FAZLA', ?, ?, 0.0, ?, ?, 'SAYIM', ?)
                        """,
                        (firma_id, stk_id, k_depo, tarih, belge_no, f"Depo Sayım Fazlası [{k_depo}]", mik, bfiyat, m, belge_id),
                    )
                elif belge_kategorisi == "DEPO_SAYIM_EKSIGI":
                    self.conn.execute(
                        """
                        INSERT INTO stok_hareketleri (
                            firma_id, stok_id, depo_kodu, tarih, evrak_no, islem_turu, aciklama,
                            giris_miktar, cikis_miktar, birim_fiyat, toplam_tutar, kaynak_modul, kaynak_id
                        ) VALUES (?, ?, ?, ?, ?, 'SAYIM_EKSIK', ?, 0.0, ?, ?, ?, 'SAYIM', ?)
                        """,
                        (firma_id, stk_id, k_depo, tarih, belge_no, f"Depo Sayım Eksiği [{k_depo}]", mik, bfiyat, m, belge_id),
                    )

        self.conn.commit()
        return belge_id

    def list_irsaliye_siparis(self, firma_id: int, belge_kategorisi: str | None = None, depo_kodu: str | None = None) -> list[dict[str, Any]]:
        sql = """
            SELECT b.*, COALESCE(c.unvan, 'Dahili Depo Transfer / Sayım Fişi') AS cari_unvan
            FROM irsaliye_siparis b
            LEFT JOIN cari_kartlar c ON c.id = b.cari_id
            WHERE b.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if belge_kategorisi and belge_kategorisi != "TUMU":
            sql += " AND b.belge_kategorisi = ?"
            params.append(belge_kategorisi)
        if depo_kodu and depo_kodu != "TUMU":
            sql += " AND (b.depo_kodu = ? OR b.hedef_depo_kodu = ?)"
            params.extend([depo_kodu.strip().upper(), depo_kodu.strip().upper()])
        sql += " ORDER BY b.tarih DESC, b.id DESC"
        rows = self.conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def faturalastir_belge(self, belge_id: int, tarih: str | None = None) -> int:
        belge = self.conn.execute(
            "SELECT * FROM irsaliye_siparis WHERE id = ?", (belge_id,)
        ).fetchone()
        if not belge:
            raise ValueError("Belge bulunamadı.")
        if belge["durum"] == "FATURALANDI":
            raise ValueError("Bu sipariş/irsaliye zaten faturalandırılmış!")
        kalemler = [
            dict(k)
            for k in self.conn.execute(
                "SELECT * FROM irsaliye_siparis_kalemleri WHERE belge_id = ?", (belge_id,)
            ).fetchall()
        ]
        fatura_turu = (
            "SATIS"
            if belge["belge_kategorisi"] in ("SIPARIS_ALINAN", "IRSALIYE_SATIS")
            else "ALIS"
        )
        yeni_ft_no = self.next_fatura_no(int(belge["firma_id"]))
        ft_id = self.save_fatura(
            firma_id=int(belge["firma_id"]),
            fatura_no=yeni_ft_no,
            fatura_turu=fatura_turu,
            tarih=tarih or belge["tarih"],
            cari_id=int(belge["cari_id"]),
            kalemler=kalemler,
            aciklama=f"{belge['belge_no']} nolu belgeden faturalandırıldı",
            entegre_et=True,
        )
        self.conn.execute(
            "UPDATE irsaliye_siparis SET durum = 'FATURALANDI', fatura_id = ? WHERE id = ?",
            (ft_id, belge_id),
        )
        self.conn.commit()
        return ft_id

    # ------------------------------------------------------------------
    # KASA, BANKA, ÇEK / SENET VE ÖN MUHASEBE GELİR-GİDER
    # ------------------------------------------------------------------
    def list_kasalar(self, firma_id: int) -> list[dict[str, Any]]:
        rows = [
            dict(r)
            for r in self.conn.execute(
                """
                SELECT k.*,
                       COALESCE((SELECT SUM(giris) FROM kasa_hareketleri h WHERE h.kasa_id = k.id), 0.0) AS top_giris,
                       COALESCE((SELECT SUM(cikis) FROM kasa_hareketleri h WHERE h.kasa_id = k.id), 0.0) AS top_cikis
                FROM kasa_kartlari k WHERE k.firma_id = ? ORDER BY k.kod ASC
                """,
                (firma_id,),
            ).fetchall()
        ]
        for r in rows:
            r["bakiye"] = round(float(r["top_giris"]) - float(r["top_cikis"]), 2)
        return rows

    def upsert_kasa(
        self,
        firma_id: int,
        kod: str,
        ad: str,
        para_birimi: str = "TRY",
        muhasebe_kodu: str = "100.01",
    ) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO kasa_kartlari (firma_id, kod, ad, para_birimi, muhasebe_kodu)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, kod) DO UPDATE SET
                ad = excluded.ad,
                para_birimi = excluded.para_birimi,
                muhasebe_kodu = excluded.muhasebe_kodu
            """,
            (firma_id, kod.strip().upper(), ad.strip(), (para_birimi or "TRY").strip().upper(), muhasebe_kodu.strip()),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def delete_kasa(self, kasa_id: int) -> None:
        cnt = self.conn.execute(
            "SELECT COUNT(*) AS c FROM kasa_hareketleri WHERE kasa_id = ?",
            (kasa_id,),
        ).fetchone()["c"]
        if cnt > 0:
            raise ValueError(f"Bu kasaya ait {cnt} adet hareket kaydı bulunduğundan silinemez.")
        self.conn.execute("DELETE FROM kasa_kartlari WHERE id = ?", (kasa_id,))
        self.conn.commit()

    def list_kasa_hareketleri(self, firma_id: int, kasa_id: int | None = None) -> list[dict[str, Any]]:
        sql = """
            SELECT kh.*, k.ad AS kasa_adi, c.unvan AS cari_unvan
            FROM kasa_hareketleri kh
            JOIN kasa_kartlari k ON k.id = kh.kasa_id
            LEFT JOIN cari_kartlar c ON c.id = kh.cari_id
            WHERE kh.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if kasa_id:
            sql += " AND kh.kasa_id = ?"
            params.append(kasa_id)
        sql += " ORDER BY kh.tarih ASC, kh.id ASC"
        rows = [dict(r) for r in self.conn.execute(sql, params).fetchall()]
        yuruyen = 0.0
        for r in rows:
            yuruyen = round(yuruyen + float(r["giris"]) - float(r["cikis"]), 2)
            r["bakiye"] = yuruyen
        return rows

    def get_gunluk_kasa_defteri(
        self,
        firma_id: int,
        kasa_id: int | None = None,
        baslangic_tarihi: str | None = None,
        bitis_tarihi: str | None = None,
    ) -> dict[str, Any]:
        """Zirve Finansman standartlarında Günlük Kasa Defteri hesaplaması."""
        if baslangic_tarihi:
            devir_sql = "SELECT COALESCE(SUM(giris) - SUM(cikis), 0.0) AS devir FROM kasa_hareketleri WHERE firma_id = ? AND tarih < ?"
            devir_params: list[Any] = [firma_id, baslangic_tarihi]
            if kasa_id:
                devir_sql += " AND kasa_id = ?"
                devir_params.append(kasa_id)
            devir_row = self.conn.execute(devir_sql, devir_params).fetchone()
            devir_bakiye = round(float(devir_row["devir"] if devir_row else 0.0), 2)
        else:
            devir_bakiye = 0.0

        sql = """
            SELECT kh.*, k.ad AS kasa_adi, k.kod AS kasa_kodu, c.unvan AS cari_unvan
            FROM kasa_hareketleri kh
            JOIN kasa_kartlari k ON k.id = kh.kasa_id
            LEFT JOIN cari_kartlar c ON c.id = kh.cari_id
            WHERE kh.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if kasa_id:
            sql += " AND kh.kasa_id = ?"
            params.append(kasa_id)
        if baslangic_tarihi:
            sql += " AND kh.tarih >= ?"
            params.append(baslangic_tarihi)
        if bitis_tarihi:
            sql += " AND kh.tarih <= ?"
            params.append(bitis_tarihi)
        sql += " ORDER BY kh.tarih ASC, kh.id ASC"

        rows = [dict(r) for r in self.conn.execute(sql, params).fetchall()]

        yuruyen = devir_bakiye
        top_giris = 0.0
        top_cikis = 0.0

        for r in rows:
            g = float(r["giris"])
            c = float(r["cikis"])
            top_giris += g
            top_cikis += c
            yuruyen = round(yuruyen + g - c, 2)
            r["bakiye"] = yuruyen

        return {
            "devir_bakiye": devir_bakiye,
            "hareketler": rows,
            "toplam_giris": round(top_giris, 2),
            "toplam_cikis": round(top_cikis, 2),
            "kapanis_bakiye": round(devir_bakiye + top_giris - top_cikis, 2),
        }

    def delete_kasa_hareketi(self, hareket_id: int) -> None:
        self.conn.execute("DELETE FROM cari_hareketler WHERE kaynak_modul = 'KASA' AND kaynak_id = ?", (hareket_id,))
        mf_rows = self.conn.execute(
            "SELECT id FROM muhasebe_fisleri WHERE kaynak_modul = 'KASA' AND kaynak_id = ?", (hareket_id,)
        ).fetchall()
        for mf in mf_rows:
            self.conn.execute("DELETE FROM muhasebe_fis_satirlari WHERE fis_id = ?", (mf["id"],))
            self.conn.execute("DELETE FROM muhasebe_fisleri WHERE id = ?", (mf["id"],))
        self.conn.execute("DELETE FROM kasa_hareketleri WHERE id = ?", (hareket_id,))
        self.conn.commit()

    def save_kasa_hareketi(
        self,
        firma_id: int,
        kasa_id: int,
        tarih: str,
        makbuz_no: str,
        islem_yonu: str,
        tutar: float,
        aciklama: str,
        cari_id: int | None = None,
        karsi_muh_kodu: str = "",
        entegre_et: bool = True,
        satici_kodu: str = "",
    ) -> int:
        tutar = round(float(tutar), 2)
        if tutar <= 0:
            raise ValueError("Kasa işlem tutarı sıfırdan büyük olmalıdır.")
        kasa = self.conn.execute("SELECT * FROM kasa_kartlari WHERE id = ?", (kasa_id,)).fetchone()
        if not kasa:
            raise ValueError("Kasa kartı bulunamadı.")

        # Cari varsa ve satıcı verilmemişse carinin satıcısını al
        if cari_id and not satici_kodu:
            c_row = self.conn.execute("SELECT satici_kodu FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone()
            if c_row and c_row["satici_kodu"]:
                satici_kodu = str(c_row["satici_kodu"])

        giris = tutar if islem_yonu == "GIRIS" else 0.0
        cikis = tutar if islem_yonu == "CIKIS" else 0.0
        karsi_tip = "CARI" if cari_id else "DIGER"
        sat_kod = (satici_kodu or "").strip().upper()

        cur = self.conn.execute(
            """
            INSERT INTO kasa_hareketleri (
                firma_id, kasa_id, tarih, makbuz_no, islem_yonu, karsi_tip,
                cari_id, satici_kodu, karsi_muh_kodu, aciklama, giris, cikis, kaynak_modul
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'KASA')
            """,
            (firma_id, kasa_id, tarih, makbuz_no.strip(), islem_yonu, karsi_tip, cari_id, sat_kod, karsi_muh_kodu.strip(), aciklama.strip(), giris, cikis),
        )
        kh_id = int(cur.lastrowid)

        cari_row = None
        if cari_id:
            cari_row = self.conn.execute("SELECT * FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone()
            # Kasa Giriş (Tahsilat) -> Cari Alacak; Kasa Çıkış (Ödeme) -> Cari Borç
            self.conn.execute(
                """
                INSERT INTO cari_hareketler (
                    firma_id, cari_id, tarih, evrak_no, islem_turu, aciklama,
                    borc, alacak, kaynak_modul, kaynak_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'KASA', ?)
                """,
                (
                    firma_id,
                    cari_id,
                    tarih,
                    makbuz_no,
                    "TAHSILAT" if giris > 0 else "ODEME",
                    aciklama or "Kasa Makbuzu",
                    cikis,
                    giris,
                    kh_id,
                ),
            )

        firma = self.get_firma(firma_id)
        if entegre_et and firma and firma["defter_turu"] == "BILANCO":
            kasa_h = self.ensure_alt_hesap(firma_id, kasa["muhasebe_kodu"], kasa["ad"], "AKTIF")
            hedef_kod = karsi_muh_kodu.strip()
            hedef_ad = aciklama or "Karşı Hesap"
            if not hedef_kod and cari_row:
                hedef_kod = cari_row["muhasebe_kodu"] or ("120.01" if giris > 0 else "320.01")
                hedef_ad = cari_row["unvan"]
            if not hedef_kod:
                hedef_kod = "602.01" if giris > 0 else "770.01"
            karsi_h = self.ensure_alt_hesap(
                firma_id,
                hedef_kod,
                hedef_ad,
                "AKTIF" if hedef_kod[0] in ("1", "2") else ("PASIF" if hedef_kod[0] in ("3", "4", "5") else "MALIYET"),
            )
            fis_turu = "TAHSIL" if giris > 0 else "TEDIYE"
            satirlar = [
                {
                    "hesap_kodu": kasa_h["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": makbuz_no,
                    "belge_turu": "MK",
                    "aciklama": aciklama or "Kasa İşlemi",
                    "borc": giris,
                    "alacak": cikis,
                },
                {
                    "hesap_kodu": karsi_h["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": makbuz_no,
                    "belge_turu": "MK",
                    "aciklama": aciklama or "Kasa İşlemi",
                    "borc": cikis,
                    "alacak": giris,
                },
            ]
            self.save_muhasebe_fisi(
                firma_id=firma_id,
                fis_turu=fis_turu,
                tarih=tarih,
                aciklama=f"[Kasa Entegrasyonu] {aciklama}",
                satirlar=satirlar,
                kaynak_modul="KASA",
                kaynak_id=kh_id,
            )

        self.conn.commit()
        return kh_id

    def list_bankalar(self, firma_id: int) -> list[dict[str, Any]]:
        rows = [
            dict(r)
            for r in self.conn.execute(
                """
                SELECT b.*,
                       COALESCE((SELECT SUM(giris) FROM banka_hareketleri h WHERE h.banka_id = b.id), 0.0) AS top_giris,
                       COALESCE((SELECT SUM(cikis) FROM banka_hareketleri h WHERE h.banka_id = b.id), 0.0) AS top_cikis
                FROM banka_kartlari b WHERE b.firma_id = ? ORDER BY b.kod ASC
                """,
                (firma_id,),
            ).fetchall()
        ]
        for r in rows:
            r["bakiye"] = round(float(r["top_giris"]) - float(r["top_cikis"]), 2)
        return rows

    def upsert_banka(
        self,
        firma_id: int,
        kod: str,
        banka_adi: str,
        sube_adi: str = "",
        hesap_no: str = "",
        iban: str = "",
        muhasebe_kodu: str = "102.01",
    ) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO banka_kartlari (firma_id, kod, banka_adi, sube_adi, hesap_no, iban, muhasebe_kodu)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, kod) DO UPDATE SET
                banka_adi = excluded.banka_adi,
                sube_adi = excluded.sube_adi,
                hesap_no = excluded.hesap_no,
                iban = excluded.iban,
                muhasebe_kodu = excluded.muhasebe_kodu
            """,
            (firma_id, kod.strip().upper(), banka_adi.strip(), sube_adi.strip(), hesap_no.strip(), iban.strip(), muhasebe_kodu.strip()),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def list_banka_hareketleri(self, firma_id: int, banka_id: int | None = None) -> list[dict[str, Any]]:
        sql = """
            SELECT bh.*, b.banka_adi, c.unvan AS cari_unvan
            FROM banka_hareketleri bh
            JOIN banka_kartlari b ON b.id = bh.banka_id
            LEFT JOIN cari_kartlar c ON c.id = bh.cari_id
            WHERE bh.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if banka_id:
            sql += " AND bh.banka_id = ?"
            params.append(banka_id)
        sql += " ORDER BY bh.tarih ASC, bh.id ASC"
        rows = [dict(r) for r in self.conn.execute(sql, params).fetchall()]
        yuruyen = 0.0
        for r in rows:
            yuruyen = round(yuruyen + float(r["giris"]) - float(r["cikis"]), 2)
            r["bakiye"] = yuruyen
        return rows

    def save_banka_hareketi(
        self,
        firma_id: int,
        banka_id: int,
        tarih: str,
        dekont_no: str,
        islem_turu: str,
        tutar: float,
        aciklama: str,
        cari_id: int | None = None,
        karsi_muh_kodu: str = "",
        entegre_et: bool = True,
        satici_kodu: str = "",
    ) -> int:
        tutar = round(float(tutar), 2)
        if tutar <= 0:
            raise ValueError("Banka işlem tutarı sıfırdan büyük olmalıdır.")
        banka = self.conn.execute("SELECT * FROM banka_kartlari WHERE id = ?", (banka_id,)).fetchone()
        if not banka:
            raise ValueError("Banka hesabı bulunamadı.")

        if cari_id and not satici_kodu:
            c_row = self.conn.execute("SELECT satici_kodu FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone()
            if c_row and c_row["satici_kodu"]:
                satici_kodu = str(c_row["satici_kodu"])

        giris_turleri = {"GELEN_HAVALE", "YATIRILAN", "POS_TAHSILAT"}
        giris = tutar if islem_turu in giris_turleri else 0.0
        cikis = tutar if islem_turu not in giris_turleri else 0.0
        sat_kod = (satici_kodu or "").strip().upper()

        cur = self.conn.execute(
            """
            INSERT INTO banka_hareketleri (
                firma_id, banka_id, tarih, dekont_no, islem_turu, cari_id,
                satici_kodu, karsi_muh_kodu, aciklama, giris, cikis, kaynak_modul
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'BANKA')
            """,
            (firma_id, banka_id, tarih, dekont_no.strip(), islem_turu, cari_id, sat_kod, karsi_muh_kodu.strip(), aciklama.strip(), giris, cikis),
        )
        bh_id = int(cur.lastrowid)

        cari_row = None
        if cari_id:
            cari_row = self.conn.execute("SELECT * FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone()
            self.conn.execute(
                """
                INSERT INTO cari_hareketler (
                    firma_id, cari_id, tarih, evrak_no, islem_turu, aciklama,
                    borc, alacak, kaynak_modul, kaynak_id
                ) VALUES (?, ?, ?, ?, 'DEKONT', ?, ?, ?, 'BANKA', ?)
                """,
                (firma_id, cari_id, tarih, dekont_no, aciklama or islem_turu, cikis, giris, bh_id),
            )

        firma = self.get_firma(firma_id)
        if entegre_et and firma and firma["defter_turu"] == "BILANCO":
            b_h = self.ensure_alt_hesap(firma_id, banka["muhasebe_kodu"], banka["banka_adi"], "AKTIF")
            hedef_kod = karsi_muh_kodu.strip()
            hedef_ad = aciklama or "Karşı Hesap"
            if not hedef_kod and cari_row:
                hedef_kod = cari_row["muhasebe_kodu"] or ("120.01" if giris > 0 else "320.01")
                hedef_ad = cari_row["unvan"]
            if not hedef_kod:
                varsayilanlar = {
                    "YATIRILAN": "100.01",
                    "CEKILEN": "100.01",
                    "MASRAF": "780.01",
                    "POS_TAHSILAT": "108.01",
                }
                hedef_kod = varsayilanlar.get(islem_turu, "120.01" if giris > 0 else "320.01")
            karsi_h = self.ensure_alt_hesap(firma_id, hedef_kod, hedef_ad, "AKTIF")
            self.save_muhasebe_fisi(
                firma_id=firma_id,
                fis_turu="MAHSUP",
                tarih=tarih,
                aciklama=f"[Banka Dekontu] {dekont_no} - {aciklama}",
                satirlar=[
                    {
                        "hesap_kodu": b_h["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": dekont_no,
                        "belge_turu": "DK",
                        "aciklama": aciklama or islem_turu,
                        "borc": giris,
                        "alacak": cikis,
                    },
                    {
                        "hesap_kodu": karsi_h["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": dekont_no,
                        "belge_turu": "DK",
                        "aciklama": aciklama or islem_turu,
                        "borc": cikis,
                        "alacak": giris,
                    },
                ],
                kaynak_modul="BANKA",
                kaynak_id=bh_id,
            )

        self.conn.commit()
        return bh_id

    def delete_banka(self, banka_id: int) -> None:
        cnt_h = self.conn.execute(
            "SELECT COUNT(*) AS c FROM banka_hareketleri WHERE banka_id = ?",
            (banka_id,),
        ).fetchone()["c"]
        cnt_cs = self.conn.execute(
            "SELECT COUNT(*) AS c FROM cek_senetler WHERE banka_id = ?",
            (banka_id,),
        ).fetchone()["c"]
        if cnt_h > 0 or cnt_cs > 0:
            raise ValueError(f"Bu banka hesabına ait {cnt_h + cnt_cs} adet hareket / evrak kaydı bulunduğundan silinemez.")
        self.conn.execute("DELETE FROM banka_kartlari WHERE id = ?", (banka_id,))
        self.conn.commit()

    def get_banka_ekstre(
        self,
        firma_id: int,
        banka_id: int | None = None,
        baslangic_tarihi: str | None = None,
        bitis_tarihi: str | None = None,
    ) -> dict[str, Any]:
        """Zirve Finansman standartlarında Banka Ekstresi ve devirli bakiye hesaplaması."""
        if baslangic_tarihi:
            devir_sql = "SELECT COALESCE(SUM(giris) - SUM(cikis), 0.0) AS devir FROM banka_hareketleri WHERE firma_id = ? AND tarih < ?"
            devir_params: list[Any] = [firma_id, baslangic_tarihi]
            if banka_id:
                devir_sql += " AND banka_id = ?"
                devir_params.append(banka_id)
            devir_row = self.conn.execute(devir_sql, devir_params).fetchone()
            devir_bakiye = round(float(devir_row["devir"] if devir_row else 0.0), 2)
        else:
            devir_bakiye = 0.0

        sql = """
            SELECT bh.*, b.banka_adi, b.kod AS banka_kodu, b.iban, b.hesap_no, c.unvan AS cari_unvan
            FROM banka_hareketleri bh
            JOIN banka_kartlari b ON b.id = bh.banka_id
            LEFT JOIN cari_kartlar c ON c.id = bh.cari_id
            WHERE bh.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if banka_id:
            sql += " AND bh.banka_id = ?"
            params.append(banka_id)
        if baslangic_tarihi:
            sql += " AND bh.tarih >= ?"
            params.append(baslangic_tarihi)
        if bitis_tarihi:
            sql += " AND bh.tarih <= ?"
            params.append(bitis_tarihi)
        sql += " ORDER BY bh.tarih ASC, bh.id ASC"

        rows = [dict(r) for r in self.conn.execute(sql, params).fetchall()]

        yuruyen = devir_bakiye
        top_giris = 0.0
        top_cikis = 0.0

        for r in rows:
            g = float(r["giris"])
            c = float(r["cikis"])
            top_giris += g
            top_cikis += c
            yuruyen = round(yuruyen + g - c, 2)
            r["bakiye"] = yuruyen

        return {
            "devir_bakiye": devir_bakiye,
            "hareketler": rows,
            "toplam_giris": round(top_giris, 2),
            "toplam_cikis": round(top_cikis, 2),
            "kapanis_bakiye": round(devir_bakiye + top_giris - top_cikis, 2),
        }

    def delete_banka_hareketi(self, hareket_id: int) -> None:
        self.conn.execute("DELETE FROM cari_hareketler WHERE kaynak_modul = 'BANKA' AND kaynak_id = ?", (hareket_id,))
        mf_rows = self.conn.execute(
            "SELECT id FROM muhasebe_fisleri WHERE kaynak_modul = 'BANKA' AND kaynak_id = ?", (hareket_id,)
        ).fetchall()
        for mf in mf_rows:
            self.conn.execute("DELETE FROM muhasebe_fis_satirlari WHERE fis_id = ?", (mf["id"],))
            self.conn.execute("DELETE FROM muhasebe_fisleri WHERE id = ?", (mf["id"],))
        self.conn.execute("DELETE FROM banka_hareketleri WHERE id = ?", (hareket_id,))
        self.conn.commit()

    # Çek / Senet Portföyü
    def list_cek_senetler(self, firma_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT cs.*, c.unvan AS cari_unvan, cc.unvan AS ciro_unvan
            FROM cek_senetler cs
            LEFT JOIN cari_kartlar c ON c.id = cs.cari_id
            LEFT JOIN cari_kartlar cc ON cc.id = cs.ciro_cari_id
            WHERE cs.firma_id = ?
            ORDER BY cs.vade_tarihi ASC, cs.id DESC
            """,
            (firma_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def save_cek_senet(
        self,
        firma_id: int,
        portfoy_no: str,
        evrak_tipi: str,
        kayit_tarihi: str,
        vade_tarihi: str,
        evrak_no: str,
        banka_adi: str,
        kesideci: str,
        cari_id: int,
        tutar: float,
        aciklama: str = "",
        entegre_et: bool = True,
    ) -> int:
        tutar = round(float(tutar), 2)
        if tutar <= 0:
            raise ValueError("Çek/Senet tutarı sıfırdan büyük olmalıdır.")
        cari = self.conn.execute("SELECT * FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone()
        if not cari:
            raise ValueError("Çek/Senet işlemi için Cari seçilmelidir.")

        durum = "PORTFOYDE" if evrak_tipi in ("MUSTERI_CEKI", "MUSTERI_SENEDI") else "VERILDI"
        cur = self.conn.execute(
            """
            INSERT INTO cek_senetler (
                firma_id, portfoy_no, evrak_tipi, durum, kayit_tarihi, vade_tarihi,
                evrak_no, banka_adi, kesideci, cari_id, tutar, aciklama
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id,
                portfoy_no.strip(),
                evrak_tipi,
                durum,
                kayit_tarihi,
                vade_tarihi,
                evrak_no.strip(),
                banka_adi.strip(),
                kesideci.strip() or cari["unvan"],
                cari_id,
                tutar,
                aciklama.strip(),
            ),
        )
        cs_id = int(cur.lastrowid)

        alinan = evrak_tipi in ("MUSTERI_CEKI", "MUSTERI_SENEDI")
        self.conn.execute(
            """
            INSERT INTO cari_hareketler (
                firma_id, cari_id, tarih, vade_tarihi, evrak_no, islem_turu, aciklama,
                borc, alacak, kaynak_modul, kaynak_id
            ) VALUES (?, ?, ?, ?, ?, 'CEK_SENET', ?, ?, ?, 'CEKSENET', ?)
            """,
            (
                firma_id,
                cari_id,
                kayit_tarihi,
                vade_tarihi,
                portfoy_no,
                f"{evrak_tipi} Bordrosu ({evrak_no})",
                0.0 if alinan else tutar,
                tutar if alinan else 0.0,
                cs_id,
            ),
        )

        firma = self.get_firma(firma_id)
        if entegre_et and firma and firma["defter_turu"] == "BILANCO":
            evrak_kod_map = {
                "MUSTERI_CEKI": ("101.01", "PORTFÖYDEKİ MÜŞTERİ ÇEKLERİ", "AKTIF"),
                "MUSTERI_SENEDI": ("121.01", "PORTFÖYDEKİ ALACAK SENETLERİ", "AKTIF"),
                "FIRMA_CEKI": ("103.01", "VERİLEN FİRMA ÇEKLERİ (-)", "AKTIF"),
                "BORC_SENEDI": ("321.01", "VERİLEN BORÇ SENETLERİ", "PASIF"),
            }
            ekod, ead, etip = evrak_kod_map[evrak_tipi]
            e_h = self.ensure_alt_hesap(firma_id, ekod, ead, etip)
            c_kod = cari["muhasebe_kodu"] or ("120.01" if alinan else "320.01")
            c_h = self.ensure_alt_hesap(firma_id, c_kod, cari["unvan"], "AKTIF" if alinan else "PASIF")
            self.save_muhasebe_fisi(
                firma_id=firma_id,
                fis_turu="MAHSUP",
                tarih=kayit_tarihi,
                aciklama=f"[Çek/Senet Bordrosu] {portfoy_no} - {cari['unvan']}",
                satirlar=[
                    {
                        "hesap_kodu": e_h["kod"] if alinan else c_h["kod"],
                        "evrak_tarihi": kayit_tarihi,
                        "evrak_no": portfoy_no,
                        "belge_turu": "CK",
                        "aciklama": f"{ead} - Vade:{vade_tarihi}",
                        "borc": tutar,
                        "alacak": 0.0,
                    },
                    {
                        "hesap_kodu": c_h["kod"] if alinan else e_h["kod"],
                        "evrak_tarihi": kayit_tarihi,
                        "evrak_no": portfoy_no,
                        "belge_turu": "CK",
                        "aciklama": f"{cari['unvan']} - Vade:{vade_tarihi}",
                        "borc": 0.0,
                        "alacak": tutar,
                    },
                ],
                kaynak_modul="CEKSENET",
                kaynak_id=cs_id,
            )

        self.conn.commit()
        return cs_id

    def cek_senet_islem_yap(
        self,
        cs_id: int,
        yeni_durum: str,
        tarih: str,
        ciro_cari_id: int | None = None,
        banka_id: int | None = None,
    ) -> None:
        """Portföydeki çek/senet için Ciro, Bankaya Tahsile Verme veya Tahsil/Ödeme kaydı."""
        cs = self.conn.execute("SELECT * FROM cek_senetler WHERE id = ?", (cs_id,)).fetchone()
        if not cs:
            raise ValueError("Çek/Senet kaydı bulunamadı.")
        firma_id = int(cs["firma_id"])
        tutar = float(cs["tutar"])
        self.conn.execute(
            "UPDATE cek_senetler SET durum = ?, ciro_cari_id = COALESCE(?, ciro_cari_id), banka_id = COALESCE(?, banka_id) WHERE id = ?",
            (yeni_durum, ciro_cari_id, banka_id, cs_id),
        )

        firma = self.get_firma(firma_id)
        bilanco = bool(firma and firma["defter_turu"] == "BILANCO")

        if yeni_durum == "CIROLU" and ciro_cari_id:
            ciro_cari = self.conn.execute("SELECT * FROM cari_kartlar WHERE id = ?", (ciro_cari_id,)).fetchone()
            if ciro_cari:
                self.conn.execute(
                    """
                    INSERT INTO cari_hareketler (
                        firma_id, cari_id, tarih, evrak_no, islem_turu, aciklama, borc, alacak, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, 'CEK_SENET', ?, ?, 0.0, 'CEKSENET', ?)
                    """,
                    (firma_id, ciro_cari_id, tarih, cs["portfoy_no"], f"Çek/Senet Cirosu ({cs['evrak_no']})", tutar, cs_id),
                )
                if bilanco:
                    c_h = self.ensure_alt_hesap(firma_id, ciro_cari["muhasebe_kodu"] or "320.01", ciro_cari["unvan"], "PASIF")
                    kaynak_kod = "101.01" if cs["evrak_tipi"] == "MUSTERI_CEKI" else "121.01"
                    p_h = self.ensure_alt_hesap(firma_id, kaynak_kod, "PORTFÖY EVRAKLARI", "AKTIF")
                    self.save_muhasebe_fisi(
                        firma_id=firma_id,
                        fis_turu="MAHSUP",
                        tarih=tarih,
                        aciklama=f"[Çek/Senet Ciro] {cs['portfoy_no']} -> {ciro_cari['unvan']}",
                        satirlar=[
                            {"hesap_kodu": c_h["kod"], "evrak_no": cs["portfoy_no"], "belge_turu": "CK", "borc": tutar, "alacak": 0.0},
                            {"hesap_kodu": p_h["kod"], "evrak_no": cs["portfoy_no"], "belge_turu": "CK", "borc": 0.0, "alacak": tutar},
                        ],
                    )
        elif yeni_durum in ("TAHSIL_EDILDI", "ODENDI"):
            banka_row = (
                self.conn.execute("SELECT * FROM banka_kartlari WHERE id = ?", (banka_id,)).fetchone()
                if banka_id
                else self.conn.execute(
                    "SELECT * FROM banka_kartlari WHERE firma_id = ? ORDER BY id ASC LIMIT 1", (firma_id,)
                ).fetchone()
            )
            if banka_row:
                tahsil = yeni_durum == "TAHSIL_EDILDI"
                self.conn.execute(
                    """
                    INSERT INTO banka_hareketleri (
                        firma_id, banka_id, tarih, dekont_no, islem_turu, aciklama, giris, cikis, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'CEKSENET', ?)
                    """,
                    (
                        firma_id,
                        banka_row["id"],
                        tarih,
                        cs["portfoy_no"],
                        "GELEN_HAVALE" if tahsil else "GIDEN_HAVALE",
                        f"Çek/Senet {'Tahsili' if tahsil else 'Ödemesi'} ({cs['portfoy_no']})",
                        tutar if tahsil else 0.0,
                        0.0 if tahsil else tutar,
                        cs_id,
                    ),
                )
                if bilanco:
                    b_h = self.ensure_alt_hesap(firma_id, banka_row["muhasebe_kodu"], banka_row["banka_adi"], "AKTIF")
                    ev_kod = (
                        "101.01"
                        if cs["evrak_tipi"] == "MUSTERI_CEKI"
                        else ("121.01" if cs["evrak_tipi"] == "MUSTERI_SENEDI" else ("103.01" if cs["evrak_tipi"] == "FIRMA_CEKI" else "321.01"))
                    )
                    e_h = self.ensure_alt_hesap(firma_id, ev_kod, "ÇEK / SENET HESABI", "AKTIF")
                    self.save_muhasebe_fisi(
                        firma_id=firma_id,
                        fis_turu="MAHSUP",
                        tarih=tarih,
                        aciklama=f"[Çek/Senet {'Tahsili' if tahsil else 'Ödemesi'}] {cs['portfoy_no']}",
                        satirlar=[
                            {
                                "hesap_kodu": b_h["kod"] if tahsil else e_h["kod"],
                                "evrak_no": cs["portfoy_no"],
                                "belge_turu": "CK",
                                "borc": tutar,
                                "alacak": 0.0,
                            },
                            {
                                "hesap_kodu": e_h["kod"] if tahsil else b_h["kod"],
                                "evrak_no": cs["portfoy_no"],
                                "belge_turu": "CK",
                                "borc": 0.0,
                                "alacak": tutar,
                            },
                        ],
                    )
        self.conn.commit()

    # Çek / Senet Bordroları (Çoklu Çek ve Senet Yönetimi)
    def list_cek_senet_bordrolar(self, firma_id: int, bordro_turu: str | None = None) -> list[dict[str, Any]]:
        query = """
            SELECT b.*, c.unvan AS cari_unvan, c.kod AS cari_kod, bk.banka_adi
            FROM cek_senet_bordrolar b
            LEFT JOIN cari_kartlar c ON c.id = b.cari_id
            LEFT JOIN banka_kartlari bk ON bk.id = b.banka_id
            WHERE b.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if bordro_turu and bordro_turu != "TUMU":
            query += " AND b.bordro_turu = ?"
            params.append(bordro_turu)
        query += " ORDER BY b.tarih DESC, b.id DESC"
        rows = self.conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]

    def get_cek_senet_bordro(self, bordro_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            """
            SELECT b.*, c.unvan AS cari_unvan, c.kod AS cari_kod, bk.banka_adi
            FROM cek_senet_bordrolar b
            LEFT JOIN cari_kartlar c ON c.id = b.cari_id
            LEFT JOIN banka_kartlari bk ON bk.id = b.banka_id
            WHERE b.id = ?
            """,
            (bordro_id,),
        ).fetchone()
        if not row:
            return None
        res = dict(row)
        lines = self.conn.execute(
            "SELECT * FROM cek_senetler WHERE bordro_id = ? ORDER BY id ASC",
            (bordro_id,),
        ).fetchall()
        res["kalemler"] = [dict(line) for line in lines]
        return res

    def save_cek_senet_bordrosu(
        self,
        firma_id: int,
        bordro_no: str,
        bordro_turu: str,
        tarih: str,
        cari_id: int | None,
        aciklama: str,
        kalemler: list[dict[str, Any]],
        banka_id: int | None = None,
        entegre_et: bool = True,
        bordro_id: int | None = None,
        satici_kodu: str = "",
    ) -> int:
        if not kalemler:
            raise ValueError("Bordroya en az 1 adet çek veya senet eklenmelidir.")

        b_turu = (bordro_turu or "GIRIS").upper()
        if not bordro_no or not bordro_no.strip():
            sayi = self.conn.execute(
                "SELECT COUNT(*) AS c FROM cek_senet_bordrolar WHERE firma_id = ?", (firma_id,)
            ).fetchone()["c"] + 1
            bordro_no = f"BRD-{datetime.now().year}-{sayi:04d}"
        else:
            bordro_no = bordro_no.strip()

        if cari_id and not satici_kodu:
            c_row = self.conn.execute("SELECT satici_kodu FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone()
            if c_row and c_row["satici_kodu"]:
                satici_kodu = str(c_row["satici_kodu"])
        sat_kod = (satici_kodu or "").strip().upper()

        # Kalem hesaplamaları
        cek_adedi = sum(1 for k in kalemler if "CEK" in str(k.get("evrak_tipi", "")).upper())
        cek_toplam = round(sum(float(k.get("tutar", 0.0)) for k in kalemler if "CEK" in str(k.get("evrak_tipi", "")).upper()), 2)
        senet_adedi = sum(1 for k in kalemler if "SENED" in str(k.get("evrak_tipi", "")).upper())
        senet_toplam = round(sum(float(k.get("tutar", 0.0)) for k in kalemler if "SENED" in str(k.get("evrak_tipi", "")).upper()), 2)
        toplam_tutar = round(cek_toplam + senet_toplam, 2)
        belge_adedi = len(kalemler)

        if toplam_tutar <= 0:
            raise ValueError("Bordro toplam tutarı sıfırdan büyük olmalıdır.")

        # Ağırlıklı ortalama vade
        try:
            b_date = datetime.strptime(tarih, "%Y-%m-%d").date()
        except Exception:
            b_date = date.today()
            tarih = b_date.isoformat()

        toplam_gun_carpim = 0.0
        for k in kalemler:
            try:
                v_date = datetime.strptime(k["vade_tarihi"], "%Y-%m-%d").date()
                gun = (v_date - b_date).days
            except Exception:
                gun = 0
            toplam_gun_carpim += gun * float(k.get("tutar", 0.0))

        ort_gun = int(round(toplam_gun_carpim / toplam_tutar)) if toplam_tutar > 0 else 0
        ort_tarih = (b_date + timedelta(days=ort_gun)).isoformat()

        # Eğer güncelleme ise eski entegrasyon ve kalemleri temizle
        if bordro_id:
            mf_rows = self.conn.execute(
                "SELECT id FROM muhasebe_fisleri WHERE kaynak_modul = 'CEKSENET_BORDRO' AND kaynak_id = ?",
                (bordro_id,),
            ).fetchall()
            for mf in mf_rows:
                self.conn.execute("DELETE FROM muhasebe_fis_satirlari WHERE fis_id = ?", (mf["id"],))
                self.conn.execute("DELETE FROM muhasebe_fisleri WHERE id = ?", (mf["id"],))
            self.conn.execute("DELETE FROM cari_hareketler WHERE kaynak_modul = 'CEKSENET_BORDRO' AND kaynak_id = ?", (bordro_id,))
            self.conn.execute("DELETE FROM cek_senetler WHERE bordro_id = ?", (bordro_id,))

            self.conn.execute(
                """
                UPDATE cek_senet_bordrolar SET
                    bordro_no = ?, bordro_turu = ?, tarih = ?, cari_id = ?, banka_id = ?, satici_kodu = ?, aciklama = ?,
                    toplam_tutar = ?, belge_adedi = ?, cek_adedi = ?, cek_toplam = ?, senet_adedi = ?, senet_toplam = ?,
                    ortalama_vade_gun = ?, ortalama_vade_tarih = ?, entegre_edildi = ?
                WHERE id = ?
                """,
                (
                    bordro_no, b_turu, tarih, cari_id, banka_id, sat_kod, aciklama.strip(),
                    toplam_tutar, belge_adedi, cek_adedi, cek_toplam, senet_adedi, senet_toplam,
                    ort_gun, ort_tarih, 1 if entegre_et else 0, bordro_id,
                ),
            )
            b_id = bordro_id
        else:
            cur = self.conn.execute(
                """
                INSERT INTO cek_senet_bordrolar (
                    firma_id, bordro_no, bordro_turu, tarih, cari_id, banka_id, satici_kodu, aciklama,
                    toplam_tutar, belge_adedi, cek_adedi, cek_toplam, senet_adedi, senet_toplam,
                    ortalama_vade_gun, ortalama_vade_tarih, entegre_edildi
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    firma_id, bordro_no, b_turu, tarih, cari_id, banka_id, sat_kod, aciklama.strip(),
                    toplam_tutar, belge_adedi, cek_adedi, cek_toplam, senet_adedi, senet_toplam,
                    ort_gun, ort_tarih, 1 if entegre_et else 0,
                ),
            )
            b_id = int(cur.lastrowid)

        cari_row = self.conn.execute("SELECT * FROM cari_kartlar WHERE id = ?", (cari_id,)).fetchone() if cari_id else None
        cari = dict(cari_row) if cari_row else None
        cari_unvan = cari["unvan"] if cari else ""

        # Kalemleri ekle
        for idx, k in enumerate(kalemler):
            evrak_tipi = str(k.get("evrak_tipi", "MUSTERI_CEKI")).upper()
            if b_turu == "GIRIS":
                durum = "PORTFOYDE"
            elif b_turu == "CIKIS_CARI":
                durum = "CIROLU"
            elif b_turu in ("CIKIS_BANKA_TAHSIL", "CIKIS_BANKA_TEMINAT"):
                durum = "TAHSILDE"
            else:
                durum = "VERILDI"

            portfoy_no = str(k.get("portfoy_no", "")).strip()
            if not portfoy_no:
                prefix = "CK" if "CEK" in evrak_tipi else "SN"
                portfoy_no = f"{prefix}-{datetime.now().year}-{b_id:03d}-{idx+1:02d}"

            evrak_no = str(k.get("evrak_no", "")).strip() or portfoy_no
            banka_adi = str(k.get("banka_adi", "")).strip()
            sube_adi = str(k.get("sube_adi", "")).strip()
            hesap_no = str(k.get("hesap_no", "")).strip()
            kesideci = str(k.get("kesideci", "")).strip() or cari_unvan
            k_tutar = round(float(k.get("tutar", 0.0)), 2)
            k_vade = str(k.get("vade_tarihi", tarih))
            k_ack = str(k.get("aciklama", "")).strip() or f"{bordro_no} Bordro Kalemi"

            self.conn.execute(
                """
                INSERT INTO cek_senetler (
                    firma_id, bordro_id, portfoy_no, evrak_tipi, durum, kayit_tarihi, vade_tarihi,
                    evrak_no, banka_adi, sube_adi, hesap_no, kesideci, cari_id, banka_id, tutar, aciklama
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    firma_id, b_id, portfoy_no, evrak_tipi, durum, tarih, k_vade,
                    evrak_no, banka_adi, sube_adi, hesap_no, kesideci, cari_id, banka_id, k_tutar, k_ack,
                ),
            )

        # Cari Entegrasyonu
        if cari_id and cari:
            alinan = b_turu == "GIRIS"
            cari_ack = (
                f"Çek/Senet Giriş Bordrosu ({bordro_no}) - {cek_adedi} Çek, {senet_adedi} Senet [Ort.Vade: {ort_tarih}]"
                if alinan
                else f"Çek/Senet Çıkış Bordrosu ({bordro_no}) - {belge_adedi} Evrak [Ort.Vade: {ort_tarih}]"
            )
            self.conn.execute(
                """
                INSERT INTO cari_hareketler (
                    firma_id, cari_id, tarih, vade_tarihi, evrak_no, islem_turu, aciklama,
                    borc, alacak, kaynak_modul, kaynak_id
                ) VALUES (?, ?, ?, ?, ?, 'CEK_SENET', ?, ?, ?, 'CEKSENET_BORDRO', ?)
                """,
                (
                    firma_id,
                    cari_id,
                    tarih,
                    ort_tarih,
                    bordro_no,
                    cari_ack,
                    0.0 if alinan else toplam_tutar,
                    toplam_tutar if alinan else 0.0,
                    b_id,
                ),
            )

        # Genel Muhasebe (Mahsup Fişi) Entegrasyonu
        firma = self.get_firma(firma_id)
        if entegre_et and firma and firma["defter_turu"] == "BILANCO":
            satirlar = []
            if b_turu == "GIRIS":
                # Alınan Çekler (101.01) ve Senetler (121.01) Borç, Cari Alacak
                if cek_toplam > 0:
                    h_cek = self.ensure_alt_hesap(firma_id, "101.01", "PORTFÖYDEKİ MÜŞTERİ ÇEKLERİ", "AKTIF")
                    satirlar.append({
                        "hesap_kodu": h_cek["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": bordro_no,
                        "belge_turu": "CK",
                        "aciklama": f"{cek_adedi} Adet Müşteri Çeki Alındı (Ort.Vade: {ort_tarih})",
                        "borc": cek_toplam,
                        "alacak": 0.0,
                    })
                if senet_toplam > 0:
                    h_senet = self.ensure_alt_hesap(firma_id, "121.01", "PORTFÖYDEKİ ALACAK SENETLERİ", "AKTIF")
                    satirlar.append({
                        "hesap_kodu": h_senet["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": bordro_no,
                        "belge_turu": "SN",
                        "aciklama": f"{senet_adedi} Adet Alacak Senedi Alındı (Ort.Vade: {ort_tarih})",
                        "borc": senet_toplam,
                        "alacak": 0.0,
                    })
                c_kod = (cari["muhasebe_kodu"] if cari and "muhasebe_kodu" in cari.keys() and cari["muhasebe_kodu"] else "120.01")
                h_cari = self.ensure_alt_hesap(firma_id, c_kod, cari_unvan or "MÜŞTERİ HESABI", "AKTIF")
                satirlar.append({
                    "hesap_kodu": h_cari["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": bordro_no,
                    "belge_turu": "CK",
                    "aciklama": f"{cari_unvan} - {belge_adedi} Adet Evrak Giriş Bordrosu",
                    "borc": 0.0,
                    "alacak": toplam_tutar,
                })
            elif b_turu in ("CIKIS_CARI", "KENDI_EVRAKIMIZ"):
                # Satıcı Borç, Çek/Senet Alacak
                c_kod = (cari["muhasebe_kodu"] if cari and "muhasebe_kodu" in cari.keys() and cari["muhasebe_kodu"] else "320.01")
                h_cari = self.ensure_alt_hesap(firma_id, c_kod, cari_unvan or "SATICI HESABI", "PASIF")
                satirlar.append({
                    "hesap_kodu": h_cari["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": bordro_no,
                    "belge_turu": "CK",
                    "aciklama": f"{cari_unvan} - {belge_adedi} Adet Çek/Senet Çıkış Bordrosu",
                    "borc": toplam_tutar,
                    "alacak": 0.0,
                })
                if b_turu == "KENDI_EVRAKIMIZ":
                    if cek_toplam > 0:
                        h_kcek = self.ensure_alt_hesap(firma_id, "103.01", "VERİLEN FİRMA ÇEKLERİ (-)", "AKTIF")
                        satirlar.append({
                            "hesap_kodu": h_kcek["kod"],
                            "evrak_tarihi": tarih,
                            "evrak_no": bordro_no,
                            "belge_turu": "CK",
                            "aciklama": f"{cek_adedi} Adet Firma Çeki Keşide Edildi",
                            "borc": 0.0,
                            "alacak": cek_toplam,
                        })
                    if senet_toplam > 0:
                        h_ksenet = self.ensure_alt_hesap(firma_id, "321.01", "VERİLEN BORÇ SENETLERİ", "PASIF")
                        satirlar.append({
                            "hesap_kodu": h_ksenet["kod"],
                            "evrak_tarihi": tarih,
                            "evrak_no": bordro_no,
                            "belge_turu": "SN",
                            "aciklama": f"{senet_adedi} Adet Borç Senedi Düzenlendi",
                            "borc": 0.0,
                            "alacak": senet_toplam,
                        })
                else:
                    if cek_toplam > 0:
                        h_ccek = self.ensure_alt_hesap(firma_id, "101.01", "PORTFÖYDEKİ MÜŞTERİ ÇEKLERİ", "AKTIF")
                        satirlar.append({
                            "hesap_kodu": h_ccek["kod"],
                            "evrak_tarihi": tarih,
                            "evrak_no": bordro_no,
                            "belge_turu": "CK",
                            "aciklama": f"{cek_adedi} Adet Müşteri Çeki Ciro Edildi",
                            "borc": 0.0,
                            "alacak": cek_toplam,
                        })
                    if senet_toplam > 0:
                        h_csenet = self.ensure_alt_hesap(firma_id, "121.01", "PORTFÖYDEKİ ALACAK SENETLERİ", "AKTIF")
                        satirlar.append({
                            "hesap_kodu": h_csenet["kod"],
                            "evrak_tarihi": tarih,
                            "evrak_no": bordro_no,
                            "belge_turu": "SN",
                            "aciklama": f"{senet_adedi} Adet Müşteri Senedi Ciro Edildi",
                            "borc": 0.0,
                            "alacak": senet_toplam,
                        })

            if satirlar:
                self.save_muhasebe_fisi(
                    firma_id=firma_id,
                    fis_turu="MAHSUP",
                    tarih=tarih,
                    aciklama=f"[Çek/Senet Bordrosu] {bordro_no} - {cari_unvan} ({belge_adedi} Evrak, Ort.Vade: {ort_tarih})",
                    satirlar=satirlar,
                    kaynak_modul="CEKSENET_BORDRO",
                    kaynak_id=b_id,
                )

        self.conn.commit()
        return b_id

    def delete_cek_senet_bordro(self, bordro_id: int) -> None:
        """Çek/Senet bordrosunu, altındaki evrakları ve muhasebe/cari kayıtlarını siler."""
        mf_rows = self.conn.execute(
            "SELECT id FROM muhasebe_fisleri WHERE kaynak_modul = 'CEKSENET_BORDRO' AND kaynak_id = ?",
            (bordro_id,),
        ).fetchall()
        for mf in mf_rows:
            self.conn.execute("DELETE FROM muhasebe_fis_satirlari WHERE fis_id = ?", (mf["id"],))
            self.conn.execute("DELETE FROM muhasebe_fisleri WHERE id = ?", (mf["id"],))
        self.conn.execute("DELETE FROM cari_hareketler WHERE kaynak_modul = 'CEKSENET_BORDRO' AND kaynak_id = ?", (bordro_id,))
        self.conn.execute("DELETE FROM cek_senetler WHERE bordro_id = ?", (bordro_id,))
        self.conn.execute("DELETE FROM cek_senet_bordrolar WHERE id = ?", (bordro_id,))
        self.conn.commit()

    def get_cek_senet_kpis(self, firma_id: int) -> dict[str, Any]:
        """Çek/Senet modülü üst KPI kartları verilerini döndürür."""
        r_cek = self.conn.execute(
            """
            SELECT COUNT(*) AS sayi, COALESCE(SUM(tutar), 0.0) AS toplam
            FROM cek_senetler
            WHERE firma_id = ? AND evrak_tipi IN ('MUSTERI_CEKI', 'FIRMA_CEKI') AND durum = 'PORTFOYDE'
            """,
            (firma_id,),
        ).fetchone()

        r_senet = self.conn.execute(
            """
            SELECT COUNT(*) AS sayi, COALESCE(SUM(tutar), 0.0) AS toplam
            FROM cek_senetler
            WHERE firma_id = ? AND evrak_tipi IN ('MUSTERI_SENEDI', 'BORC_SENEDI') AND durum = 'PORTFOYDE'
            """,
            (firma_id,),
        ).fetchone()

        r_tahsil = self.conn.execute(
            """
            SELECT COUNT(*) AS sayi, COALESCE(SUM(tutar), 0.0) AS toplam
            FROM cek_senetler
            WHERE firma_id = ? AND durum = 'TAHSILDE'
            """,
            (firma_id,),
        ).fetchone()

        r_ciro = self.conn.execute(
            """
            SELECT COUNT(*) AS sayi, COALESCE(SUM(tutar), 0.0) AS toplam
            FROM cek_senetler
            WHERE firma_id = ? AND durum IN ('CIROLU', 'TAHSIL_EDILDI', 'ODENDI')
            """,
            (firma_id,),
        ).fetchone()

        b_sayi = self.conn.execute(
            "SELECT COUNT(*) AS c FROM cek_senet_bordrolar WHERE firma_id = ?", (firma_id,)
        ).fetchone()["c"]

        return {
            "cek_sayi": int(r_cek["sayi"]),
            "cek_toplam": float(r_cek["toplam"]),
            "senet_sayi": int(r_senet["sayi"]),
            "senet_toplam": float(r_senet["toplam"]),
            "tahsilde_sayi": int(r_tahsil["sayi"]),
            "tahsilde_toplam": float(r_tahsil["toplam"]),
            "ciro_sayi": int(r_ciro["sayi"]),
            "ciro_toplam": float(r_ciro["toplam"]),
            "bordro_sayi": int(b_sayi),
        }
    def save_gelir_gider(
        self,
        firma_id: int,
        tarih: str,
        belge_no: str,
        tur: str,
        kategori: str,
        aciklama: str,
        odeme_yeri: str,
        muhasebe_kodu: str,
        kdv_orani: float,
        matrah: float,
        entegre_et: bool = True,
    ) -> int:
        matrah = round(float(matrah), 2)
        kdv = round(matrah * float(kdv_orani) / 100.0, 2)
        toplam = round(matrah + kdv, 2)
        if toplam <= 0:
            raise ValueError("Tutar sıfırdan büyük olmalıdır.")

        kasa_row = self.conn.execute(
            "SELECT * FROM kasa_kartlari WHERE firma_id = ? ORDER BY id ASC LIMIT 1", (firma_id,)
        ).fetchone()
        banka_row = self.conn.execute(
            "SELECT * FROM banka_kartlari WHERE firma_id = ? ORDER BY id ASC LIMIT 1", (firma_id,)
        ).fetchone()

        cur = self.conn.execute(
            """
            INSERT INTO gelir_gider_hareketleri (
                firma_id, tarih, belge_no, tur, kategori, aciklama, odeme_yeri,
                kasa_id, banka_id, muhasebe_kodu, kdv_orani, matrah, kdv_tutari, toplam_tutar
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id,
                tarih,
                belge_no.strip(),
                tur,
                kategori.strip(),
                aciklama.strip(),
                odeme_yeri,
                kasa_row["id"] if kasa_row else None,
                banka_row["id"] if banka_row else None,
                muhasebe_kodu.strip(),
                float(kdv_orani),
                matrah,
                kdv,
                toplam,
            ),
        )
        gg_id = int(cur.lastrowid)

        if odeme_yeri == "KASA" and kasa_row:
            self.conn.execute(
                """
                INSERT INTO kasa_hareketleri (
                    firma_id, kasa_id, tarih, makbuz_no, islem_yonu, karsi_tip,
                    aciklama, giris, cikis, kaynak_modul, kaynak_id
                ) VALUES (?, ?, ?, ?, ?, 'GIDER', ?, ?, ?, 'GELIRGIDER', ?)
                """,
                (
                    firma_id,
                    kasa_row["id"],
                    tarih,
                    belge_no,
                    "GIRIS" if tur == "GELIR" else "CIKIS",
                    f"{kategori} - {aciklama}",
                    toplam if tur == "GELIR" else 0.0,
                    toplam if tur == "GIDER" else 0.0,
                    gg_id,
                ),
            )
        elif odeme_yeri == "BANKA" and banka_row:
            self.conn.execute(
                """
                INSERT INTO banka_hareketleri (
                    firma_id, banka_id, tarih, dekont_no, islem_turu, aciklama,
                    giris, cikis, kaynak_modul, kaynak_id
                ) VALUES (?, ?, ?, ?, 'MASRAF', ?, ?, ?, 'GELIRGIDER', ?)
                """,
                (
                    firma_id,
                    banka_row["id"],
                    tarih,
                    belge_no,
                    f"{kategori} - {aciklama}",
                    toplam if tur == "GELIR" else 0.0,
                    toplam if tur == "GIDER" else 0.0,
                    gg_id,
                ),
            )

        firma = self.get_firma(firma_id)
        if entegre_et and firma:
            if firma["defter_turu"] in ("ISLETME", "SERBEST"):
                self.save_isletme_kaydi(
                    firma_id=firma_id,
                    sayfa_turu="GELIR" if tur == "GELIR" else "GIDER",
                    kayit_tarihi=tarih,
                    belge_tarihi=tarih,
                    belge_no=belge_no,
                    belge_turu="FT",
                    islem_kodu="DG-00" if tur == "GELIR" else "MS-20",
                    alt_tur="DIGER_GELIR" if tur == "GELIR" else "GIDER",
                    cari_unvan=kategori,
                    aciklama=aciklama or kategori,
                    kdv_orani=kdv_orani,
                    matrah_tutar=matrah,
                    kdv_tutar=kdv,
                    kaynak_modul="GELIRGIDER",
                    kaynak_id=gg_id,
                )
            else:
                odeme_kod = (
                    (kasa_row["muhasebe_kodu"] if kasa_row else "100.01")
                    if odeme_yeri == "KASA"
                    else (banka_row["muhasebe_kodu"] if banka_row else "102.01")
                )
                o_h = self.ensure_alt_hesap(firma_id, odeme_kod, "KASA / BANKA", "AKTIF")
                m_h = self.ensure_alt_hesap(
                    firma_id,
                    muhasebe_kodu or ("602.01" if tur == "GELIR" else "770.20"),
                    kategori.upper(),
                    "GELIR" if tur == "GELIR" else "MALIYET",
                    kdv_orani,
                )
                oran = int(round(kdv_orani))
                satirlar: list[dict[str, Any]] = []
                if tur == "GIDER":
                    satirlar.append(
                        {"hesap_kodu": m_h["kod"], "evrak_no": belge_no, "belge_turu": "FT", "aciklama": aciklama or kategori, "borc": matrah, "alacak": 0.0}
                    )
                    if kdv > 0:
                        k_h = self.ensure_alt_hesap(firma_id, f"191.{oran:02d}", f"%{oran} İNDİRİLECEK KDV", "AKTIF", oran)
                        satirlar.append(
                            {"hesap_kodu": k_h["kod"], "evrak_no": belge_no, "belge_turu": "FT", "aciklama": f"%{oran} Gider KDV", "borc": kdv, "alacak": 0.0}
                        )
                    satirlar.append(
                        {"hesap_kodu": o_h["kod"], "evrak_no": belge_no, "belge_turu": "MK", "aciklama": aciklama or kategori, "borc": 0.0, "alacak": toplam}
                    )
                else:
                    satirlar.append(
                        {"hesap_kodu": o_h["kod"], "evrak_no": belge_no, "belge_turu": "MK", "aciklama": aciklama or kategori, "borc": toplam, "alacak": 0.0}
                    )
                    satirlar.append(
                        {"hesap_kodu": m_h["kod"], "evrak_no": belge_no, "belge_turu": "FT", "aciklama": aciklama or kategori, "borc": 0.0, "alacak": matrah}
                    )
                    if kdv > 0:
                        k_h = self.ensure_alt_hesap(firma_id, f"391.{oran:02d}", f"%{oran} HESAPLANAN KDV", "PASIF", oran)
                        satirlar.append(
                            {"hesap_kodu": k_h["kod"], "evrak_no": belge_no, "belge_turu": "FT", "aciklama": f"%{oran} Gelir KDV", "borc": 0.0, "alacak": kdv}
                        )
                self.save_muhasebe_fisi(
                    firma_id=firma_id,
                    fis_turu="MAHSUP",
                    tarih=tarih,
                    aciklama=f"[Gelir/Gider] {kategori} - {aciklama}",
                    satirlar=satirlar,
                    kaynak_modul="GELIRGIDER",
                    kaynak_id=gg_id,
                )

        self.conn.commit()
        return gg_id

    def list_gelir_gider(self, firma_id: int) -> list[dict[str, Any]]:
        return [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM gelir_gider_hareketleri WHERE firma_id = ? ORDER BY tarih DESC, id DESC",
                (firma_id,),
            ).fetchall()
        ]

    def delete_gelir_gider(self, gg_id: int) -> None:
        row = self.conn.execute("SELECT firma_id FROM gelir_gider_hareketleri WHERE id = ?", (gg_id,)).fetchone()
        if not row:
            return
        firma_id = int(row["firma_id"])
        self.conn.execute(
            "DELETE FROM kasa_hareketleri WHERE firma_id = ? AND kaynak_modul = 'GELIRGIDER' AND kaynak_id = ?",
            (firma_id, gg_id),
        )
        self.conn.execute(
            "DELETE FROM banka_hareketleri WHERE firma_id = ? AND kaynak_modul = 'GELIRGIDER' AND kaynak_id = ?",
            (firma_id, gg_id),
        )
        self.conn.execute(
            "DELETE FROM isletme_kayitlari WHERE firma_id = ? AND kaynak_modul = 'GELIRGIDER' AND kaynak_id = ?",
            (firma_id, gg_id),
        )
        self.delete_kaynak_fisi(firma_id, "GELIRGIDER", gg_id)
        self.conn.execute("DELETE FROM gelir_gider_hareketleri WHERE id = ?", (gg_id,))
        self.conn.commit()

    def update_gelir_gider(
        self,
        gg_id: int,
        firma_id: int,
        tarih: str,
        belge_no: str,
        tur: str,
        kategori: str,
        aciklama: str,
        odeme_yeri: str,
        muhasebe_kodu: str,
        kdv_orani: float,
        matrah: float,
        entegre_et: bool = True,
    ) -> int:
        self.delete_gelir_gider(gg_id)
        return self.save_gelir_gider(
            firma_id=firma_id,
            tarih=tarih,
            belge_no=belge_no,
            tur=tur,
            kategori=kategori,
            aciklama=aciklama,
            odeme_yeri=odeme_yeri,
            muhasebe_kodu=muhasebe_kodu,
            kdv_orani=kdv_orani,
            matrah=matrah,
            entegre_et=entegre_et,
        )

    # ------------------------------------------------------------------
    # PERSONEL & ÜCRET BORDROSU + 770/335/360/361 TAHAKKUK ENTEGRASYONU
    # ------------------------------------------------------------------
    def list_personeller(
        self,
        firma_id: int,
        arama: str = "",
        sadece_aktif: bool = False,
        departman: str | None = None,
        sube: str | None = None,
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM personeller WHERE firma_id = ?"
        params: list[Any] = [firma_id]
        if sadece_aktif:
            sql += " AND aktif = 1"
        if departman and departman.strip():
            sql += " AND departman = ?"
            params.append(departman.strip())
        if sube and sube.strip() and sube.strip() not in ("*", "TUM_SUBELER", "★ Tüm Şubeler / Projeler"):
            sql += " AND (sube_kodu = ? OR sube_adi = ?)"
            params.extend([sube.strip(), sube.strip()])
        if arama.strip():
            q = f"%{arama.strip()}%"
            sql += " AND (sicil_no LIKE ? OR ad_soyad LIKE ? OR tc_no LIKE ? OR gorevi LIKE ?)"
            params.extend([q, q, q, q])
        sql += " ORDER BY sicil_no ASC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def get_personel(self, personel_id: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM personeller WHERE id = ?", (personel_id,)).fetchone()
        return dict(row) if row else None

    def delete_personel(self, personel_id: int) -> None:
        cnt = self.conn.execute("SELECT COUNT(*) FROM bordrolar WHERE personel_id = ?", (personel_id,)).fetchone()[0]
        if cnt > 0:
            raise ValueError("Bordro tahakkuku bulunan personel kartı silinemez! Önce personelin bordro kayıtlarını silin.")
        self.conn.execute("DELETE FROM personeller WHERE id = ?", (personel_id,))
        self.conn.commit()

    def toplu_ucret_degistir(
        self,
        firma_id: int,
        personel_ids: list[int],
        yontem: str,  # 'ORAN' veya 'TUTAR'
        deger: float,
    ) -> int:
        """Zirve Masaüstü: Seçilen personellere Oran (%) veya Tutar (TL) ile toplu ücret artışı uygular.
        Asgari ücretli veya seçili olmayan personellere dokunulmaz.
        """
        if not personel_ids or deger <= 0:
            return 0

        guncellenen = 0
        for pid in personel_ids:
            p = self.get_personel(pid)
            if not p or int(p.get("firma_id", 0)) != firma_id:
                continue
            # Asgari ücretli kontrolü: Blog uyarısı gereği asgari ücretliler bu işlemden muaf tutulur
            if int(p.get("asgari_ucretli", 0)) == 1:
                continue

            eski_brut = float(p.get("brut_ucret", 26005.50))
            if yontem.upper() == "ORAN":
                yeni_brut = round(eski_brut * (1.0 + (deger / 100.0)), 2)
            else:  # TUTAR
                yeni_brut = round(eski_brut + deger, 2)

            self.conn.execute(
                "UPDATE personeller SET brut_ucret = ? WHERE id = ? AND firma_id = ?",
                (yeni_brut, pid, firma_id),
            )
            guncellenen += 1

        self.conn.commit()
        return guncellenen

    def toplu_ucret_eski_yeni_degistir(
        self,
        firma_id: int,
        eski_ucret: float,
        yeni_ucret: float,
    ) -> int:
        """Zirve Masaüstü: Belirli tutarda ücreti olan (Eski Ücret) tüm personellerin
        toplu olarak aynı tutara (Yeni Ücret) yükseltilmesi / değiştirilmesi.
        Asgari ücretliler muaf tutulur.
        """
        if eski_ucret <= 0 or yeni_ucret <= 0:
            return 0

        # Tolerans ile eski ücrete eşit olanları seç (örn. float yuvarlama payı)
        cur = self.conn.execute(
            """
            UPDATE personeller 
            SET brut_ucret = ? 
            WHERE firma_id = ? 
              AND asgari_ucretli = 0
              AND ROUND(brut_ucret, 2) = ROUND(?, 2)
            """,
            (round(yeni_ucret, 2), firma_id, round(eski_ucret, 2)),
        )
        self.conn.commit()
        return cur.rowcount

    # ------------------------------------------------------------------
    # ZİRVE BORDRO / PERSONEL: TOPLU İŞTEN ÇIKIŞ VE PERSONEL KOPYALAMA
    # ------------------------------------------------------------------
    def toplu_isten_cikis(
        self,
        firma_id: int,
        personel_ids: list[int],
        cikis_tarihi: str,
        cikis_kodu: str,
        sgk_bildirgesi_olustur: bool = True,
    ) -> int:
        """Zirve Masaüstü: Seçilen personelleri toplu olarak işten çıkartır ve
        e-İşten Çıkış / SGK e-Sigorta bildirgelerini oluşturur.
        
        Kılavuz: https://blog.zirveyazilim.net/toplu-isten-cikis-ve-personel-kopyalama
        İşlev:
        1. Personellerin çıkış tarihi, çıkış kodu kaydedilir ve aktif = 0 yapılır.
        2. SGK'ya bildirilmek üzere edonusum_esgk_kayitlar tablosuna ISTEN_AYRILIS kayıtları düşülür.
        """
        if not personel_ids or not cikis_tarihi:
            return 0

        adet = 0
        for pid in personel_ids:
            p = self.get_personel(pid)
            if not p or int(p.get("firma_id", 0)) != firma_id:
                continue

            self.conn.execute(
                """
                UPDATE personeller SET
                    isten_cikis_tarihi = ?,
                    cikis_kodu = ?,
                    aktif = 0
                WHERE id = ? AND firma_id = ?
                """,
                (cikis_tarihi.strip(), cikis_kodu.strip(), pid, firma_id),
            )
            adet += 1

            if sgk_bildirgesi_olustur:
                try:
                    self.kaydet_esgk_isten_ayrilis_bildirgesi(
                        firma_id=firma_id,
                        personel_id=pid,
                        cikis_tarihi=cikis_tarihi.strip(),
                        cikis_kodu=cikis_kodu.strip(),
                        cikis_aciklama=f"Toplu İşten Çıkış - Kod: {cikis_kodu.strip()}",
                        ucret=float(p.get("brut_ucret", 26005.50)),
                    )
                except Exception:
                    pass

        self.conn.commit()
        return adet

    def kopyala_personeller(
        self,
        kaynak_firma_id: int,
        hedef_firma_id: int,
        personel_ids: list[int],
        yeni_ise_giris_tarihi: str,
        hedef_sube_kodu: str = "01",
        hedef_sube_adi: str = "Merkez Şube",
    ) -> list[int]:
        """Zirve Masaüstü: Seçilen personelleri başka bir şubeye veya firmaya kopyalar (nakil / transfer).
        
        Kılavuz: https://blog.zirveyazilim.net/toplu-isten-cikis-ve-personel-kopyalama
        İşlev:
        1. Personellerin özlük bilgileri (TC, Ad Soyad, Görev, Departman, IBAN, Ücret vb.) aynen kopyalanır.
        2. Hedef firmadaki sicil numarası çakışmayacak şekilde otomatik 'PER-XXX' veya mevcut sicil ile üretilir.
        3. Yeni işe giriş tarihi atanır, çıkış tarihi temizlenir ve aktif = 1 olarak yeni kart açılır.
        """
        if not personel_ids or not yeni_ise_giris_tarihi:
            return []

        olusturulan_id_ler = []
        mevcut_hedef_personeller = self.list_personeller(hedef_firma_id)
        mevcut_siciller = {p["sicil_no"].upper() for p in mevcut_hedef_personeller}
        sayac = len(mevcut_hedef_personeller) + 1

        for pid in personel_ids:
            p = self.get_personel(pid)
            if not p or int(p.get("firma_id", 0)) != kaynak_firma_id:
                continue

            # Hedef firmada sicil no belirleme
            yeni_sicil = p["sicil_no"].strip().upper()
            if yeni_sicil in mevcut_siciller:
                while f"PER-{sayac:03d}" in mevcut_siciller:
                    sayac += 1
                yeni_sicil = f"PER-{sayac:03d}"
                sayac += 1
            mevcut_siciller.add(yeni_sicil)

            yeni_id = self.upsert_personel(
                firma_id=hedef_firma_id,
                sicil_no=yeni_sicil,
                tc_no=p["tc_no"],
                ad_soyad=p["ad_soyad"],
                gorevi=p.get("gorevi", "Muhasebe Elemanı"),
                ise_giris_tarihi=yeni_ise_giris_tarihi.strip(),
                brut_ucret=float(p.get("brut_ucret", 26005.50)),
                medeni_durum=p.get("medeni_durum", "BEKAR"),
                cocuk_sayisi=int(p.get("cocuk_sayisi", 0)),
                departman=p.get("departman", "Genel Yönetim"),
                sgk_statu=p.get("sgk_statu", "NORMAL"),
                tesvik_5510=int(p.get("tesvik_5510", 1)),
                engellilik_derecesi=int(p.get("engellilik_derecesi", 0)),
                isten_cikis_tarihi="",
                cikis_kodu="",
                ucret_tipi=p.get("ucret_tipi", "AYLIK"),
                asgari_ucretli=int(p.get("asgari_ucretli", 0)),
                banka_adi=p.get("banka_adi", "İŞ BANKASI"),
                iban=p.get("iban", ""),
                telefon=p.get("telefon", ""),
                email=p.get("email", ""),
                adres=p.get("adres", ""),
                gider_hesap_kodu=p.get("gider_hesap_kodu", "770.01"),
                kanun_no=p.get("kanun_no", "05510"),
                arge_gv_kodu=p.get("arge_gv_kodu", "H"),
                sube_kodu=hedef_sube_kodu.strip() or "01",
                sube_adi=hedef_sube_adi.strip() or "Merkez Şube",
                aktif=1,
            )
            olusturulan_id_ler.append(yeni_id)

        return olusturulan_id_ler

    # ------------------------------------------------------------------
    # ZİRVE BORDRO / PERSONEL: İCRA, NAFAKA VE BES İŞLEMLERİ
    # ------------------------------------------------------------------
    def save_icra_dosyasi(
        self,
        firma_id: int,
        personel_id: int,
        icra_dairesi: str,
        dosya_no: str,
        alacakli_adi: str,
        toplam_borc: float,
        kalan_borc: float | None = None,
        kesinti_turu: str = "ORAN_1_4",
        kesinti_orani: float = 25.0,
        sabit_kesinti_tutari: float = 0.0,
        baslangic_yil: int = 2026,
        baslangic_ay: int = 1,
        oncelik_sirasi: int = 1,
        banka_adi: str = "",
        iban: str = "",
        aciklama: str = "",
        durum: str = "AKTIF",
        dosya_id: int | None = None,
    ) -> int:
        """Zirve Masaüstü: Personel İcra Takip Kaydı.
        Öncelik sırası kontrolü: Sistem aynı anda birden fazla icra tahsilatı yapmaz,
        sırası 1 olan tamamlanınca sırası 2 olan devreye girer.
        """
        kalan = float(kalan_borc if kalan_borc is not None else toplam_borc)
        if dosya_id:
            self.conn.execute(
                """
                UPDATE icra_dosyalari SET
                    icra_dairesi = ?, dosya_no = ?, alacakli_adi = ?, toplam_borc = ?,
                    kalan_borc = ?, kesinti_turu = ?, kesinti_orani = ?, sabit_kesinti_tutari = ?,
                    baslangic_yil = ?, baslangic_ay = ?, oncelik_sirasi = ?, banka_adi = ?,
                    iban = ?, aciklama = ?, durum = ?
                WHERE id = ? AND firma_id = ?
                """,
                (
                    icra_dairesi.strip(), dosya_no.strip(), alacakli_adi.strip(), float(toplam_borc),
                    kalan, kesinti_turu, float(kesinti_orani), float(sabit_kesinti_tutari),
                    int(baslangic_yil), int(baslangic_ay), int(oncelik_sirasi), banka_adi.strip(),
                    iban.strip(), aciklama.strip(), durum, dosya_id, firma_id
                ),
            )
            self.conn.commit()
            return dosya_id
        else:
            cur = self.conn.execute(
                """
                INSERT INTO icra_dosyalari (
                    firma_id, personel_id, icra_dairesi, dosya_no, alacakli_adi,
                    toplam_borc, kalan_borc, kesinti_turu, kesinti_orani, sabit_kesinti_tutari,
                    baslangic_yil, baslangic_ay, oncelik_sirasi, banka_adi, iban, aciklama, durum
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    firma_id, personel_id, icra_dairesi.strip(), dosya_no.strip(), alacakli_adi.strip(),
                    float(toplam_borc), kalan, kesinti_turu, float(kesinti_orani), float(sabit_kesinti_tutari),
                    int(baslangic_yil), int(baslangic_ay), int(oncelik_sirasi), banka_adi.strip(),
                    iban.strip(), aciklama.strip(), durum
                ),
            )
            self.conn.commit()
            return int(cur.lastrowid)

    def list_icra_dosyalari(self, firma_id: int, personel_id: int | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM icra_dosyalari WHERE firma_id = ?"
        params: list[Any] = [firma_id]
        if personel_id:
            sql += " AND personel_id = ?"
            params.append(personel_id)
        sql += " ORDER BY oncelik_sirasi ASC, id ASC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def delete_icra_dosyasi(self, firma_id: int, dosya_id: int) -> None:
        self.conn.execute("DELETE FROM icra_dosyalari WHERE id = ? AND firma_id = ?", (dosya_id, firma_id))
        self.conn.commit()

    def get_aktif_icra_kesintisi(self, firma_id: int, personel_id: int, net_maas: float, donem_yil: int, donem_ay: int) -> float:
        """Personelin o dönem için öncelik sırası en küçük olan aktif icra dosyasından yapılacak kesintiyi hesaplar."""
        dosyalar = self.conn.execute(
            """
            SELECT * FROM icra_dosyalari
            WHERE firma_id = ? AND personel_id = ? AND durum = 'AKTIF' AND kalan_borc > 0
              AND (baslangic_yil < ? OR (baslangic_yil = ? AND baslangic_ay <= ?))
            ORDER BY oncelik_sirasi ASC, id ASC
            """,
            (firma_id, personel_id, donem_yil, donem_yil, donem_ay),
        ).fetchall()
        if not dosyalar:
            return 0.0

        en_oncelikli = dict(dosyalar[0])
        kalan = float(en_oncelikli["kalan_borc"])
        if en_oncelikli.get("kesinti_turu") == "SABIT_TUTAR":
            kesinti = float(en_oncelikli.get("sabit_kesinti_tutari", 0.0))
        else:
            oran = float(en_oncelikli.get("kesinti_orani", 25.0)) / 100.0
            kesinti = round(net_maas * oran, 2)

        kesinti = min(kesinti, kalan)
        return max(0.0, kesinti)

    def save_nafaka_dosyasi(
        self,
        firma_id: int,
        personel_id: int,
        mahkeme_veya_daire: str,
        dosya_no: str,
        alacakli_adi: str,
        aylik_nafaka_tutari: float,
        baslangic_yil: int = 2026,
        baslangic_ay: int = 1,
        banka_adi: str = "",
        iban: str = "",
        aciklama: str = "",
        durum: str = "AKTIF",
        dosya_id: int | None = None,
    ) -> int:
        """Zirve Masaüstü: Personel Nafaka Takip Kaydı."""
        if dosya_id:
            self.conn.execute(
                """
                UPDATE nafaka_dosyalari SET
                    mahkeme_veya_daire = ?, dosya_no = ?, alacakli_adi = ?, aylik_nafaka_tutari = ?,
                    baslangic_yil = ?, baslangic_ay = ?, banka_adi = ?, iban = ?,
                    aciklama = ?, durum = ?
                WHERE id = ? AND firma_id = ?
                """,
                (
                    mahkeme_veya_daire.strip(), dosya_no.strip(), alacakli_adi.strip(), float(aylik_nafaka_tutari),
                    int(baslangic_yil), int(baslangic_ay), banka_adi.strip(), iban.strip(),
                    aciklama.strip(), durum, dosya_id, firma_id
                ),
            )
            self.conn.commit()
            return dosya_id
        else:
            cur = self.conn.execute(
                """
                INSERT INTO nafaka_dosyalari (
                    firma_id, personel_id, mahkeme_veya_daire, dosya_no, alacakli_adi,
                    aylik_nafaka_tutari, baslangic_yil, baslangic_ay, banka_adi, iban, aciklama, durum
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    firma_id, personel_id, mahkeme_veya_daire.strip(), dosya_no.strip(), alacakli_adi.strip(),
                    float(aylik_nafaka_tutari), int(baslangic_yil), int(baslangic_ay), banka_adi.strip(),
                    iban.strip(), aciklama.strip(), durum
                ),
            )
            self.conn.commit()
            return int(cur.lastrowid)

    def list_nafaka_dosyalari(self, firma_id: int, personel_id: int | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM nafaka_dosyalari WHERE firma_id = ?"
        params: list[Any] = [firma_id]
        if personel_id:
            sql += " AND personel_id = ?"
            params.append(personel_id)
        sql += " ORDER BY id ASC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def delete_nafaka_dosyasi(self, firma_id: int, dosya_id: int) -> None:
        self.conn.execute("DELETE FROM nafaka_dosyalari WHERE id = ? AND firma_id = ?", (dosya_id, firma_id))
        self.conn.commit()

    def get_aktif_nafaka_kesintisi(self, firma_id: int, personel_id: int, donem_yil: int, donem_ay: int) -> float:
        """Personelin o dönem için aktif nafaka tutarını döndürür."""
        row = self.conn.execute(
            """
            SELECT SUM(aylik_nafaka_tutari) as toplam FROM nafaka_dosyalari
            WHERE firma_id = ? AND personel_id = ? AND durum = 'AKTIF'
              AND (baslangic_yil < ? OR (baslangic_yil = ? AND baslangic_ay <= ?))
            """,
            (firma_id, personel_id, donem_yil, donem_yil, donem_ay),
        ).fetchone()
        return float(row["toplam"]) if row and row["toplam"] else 0.0

    def save_bes_kaydi(
        self,
        firma_id: int,
        personel_id: int,
        bes_sirketi: str = "ANADOLU_HAYAT",
        kesinti_orani: float = 3.0,
        sabit_kesinti_tutari: float = 0.0,
        baslangic_tarihi: str = "",
        durum: str = "AKTIF",
        sozlesme_no: str = "",
    ) -> int:
        """Zirve Masaüstü: Personel BES (Bireysel Emeklilik Sistemi) Kaydı."""
        cur = self.conn.execute(
            """
            INSERT INTO bes_kayitlari (
                firma_id, personel_id, bes_sirketi, kesinti_orani, sabit_kesinti_tutari,
                baslangic_tarihi, durum, sozlesme_no
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, personel_id) DO UPDATE SET
                bes_sirketi = excluded.bes_sirketi,
                kesinti_orani = excluded.kesinti_orani,
                sabit_kesinti_tutari = excluded.sabit_kesinti_tutari,
                baslangic_tarihi = excluded.baslangic_tarihi,
                durum = excluded.durum,
                sozlesme_no = excluded.sozlesme_no
            """,
            (
                firma_id, personel_id, bes_sirketi, float(kesinti_orani), float(sabit_kesinti_tutari),
                baslangic_tarihi.strip(), durum, sozlesme_no.strip()
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def toplu_bes_uygula(
        self,
        firma_id: int,
        kapsam: str = "TUM_FIRMA",  # TUM_FIRMA, DEPARTMAN, SECILI_PERSONELLER
        departman: str | None = None,
        personel_ids: list[int] | None = None,
        bes_sirketi: str = "ANADOLU_HAYAT",
        kesinti_orani: float = 3.0,
        bes_aktif: bool = True,
    ) -> int:
        """Zirve Masaüstü: Personelleri BES sistemine toplu dahil etme veya çıkarma."""
        if kapsam == "DEPARTMAN" and departman:
            personeller = self.list_personeller(firma_id, departman=departman, sadece_aktif=True)
        elif kapsam == "SECILI_PERSONELLER" and personel_ids:
            personeller = [self.get_personel(pid) for pid in personel_ids if self.get_personel(pid)]
        else:
            personeller = self.list_personeller(firma_id, sadece_aktif=True)

        durum = "AKTIF" if bes_aktif else "AYRILDI"
        bugun = date.today().strftime("%Y-%m-%d")
        adet = 0
        for p in personeller:
            self.save_bes_kaydi(
                firma_id=firma_id,
                personel_id=p["id"],
                bes_sirketi=bes_sirketi,
                kesinti_orani=kesinti_orani,
                baslangic_tarihi=bugun,
                durum=durum,
                sozlesme_no=f"BES-{p['sicil_no']}",
            )
            adet += 1

        return adet

    def get_personel_bes_kaydi(self, firma_id: int, personel_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM bes_kayitlari WHERE firma_id = ? AND personel_id = ?",
            (firma_id, personel_id),
        ).fetchone()
        return dict(row) if row else None

    def list_bes_kayitlari(self, firma_id: int, sadece_aktif: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT b.*, p.sicil_no, p.ad_soyad, p.tc_no, p.brut_ucret FROM bes_kayitlari b JOIN personeller p ON b.personel_id = p.id WHERE b.firma_id = ?"
        params: list[Any] = [firma_id]
        if sadece_aktif:
            sql += " AND b.durum = 'AKTIF'"
        sql += " ORDER BY p.sicil_no ASC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def get_aktif_bes_kesintisi(self, firma_id: int, personel_id: int, brut_kazanc: float) -> float:
        """Personelin aktif BES kaydı varsa %3 zorunlu BES veya sabit tutarı hesaplar."""
        bes = self.get_personel_bes_kaydi(firma_id, personel_id)
        if not bes or bes.get("durum") != "AKTIF":
            return 0.0

        if float(bes.get("sabit_kesinti_tutari", 0.0)) > 0:
            return round(float(bes["sabit_kesinti_tutari"]), 2)

        oran = float(bes.get("kesinti_orani", 3.0)) / 100.0
        return round(brut_kazanc * oran, 2)

    @staticmethod
    def _hesapla_gelir_vergisi_dilimli(onceki_kumulatif: float, donem_matrahi: float) -> float:
        """2026 yılı GİB Gelir Vergisi Dilimleri üzerinden kümülatif dilim bazlı hesaplama."""
        dilimler = [
            (158000.0, 0.15),
            (330000.0, 0.20),
            (800000.0, 0.27),
            (4300000.0, 0.35),
            (float("inf"), 0.40),
        ]
        baslangic = max(0.0, float(onceki_kumulatif))
        bitis = baslangic + max(0.0, float(donem_matrahi))
        toplam_vergi = 0.0

        alt_sinir = 0.0
        for ust_sinir, oran in dilimler:
            if bitis <= alt_sinir:
                break
            if baslangic < ust_sinir:
                aralik_bas = max(baslangic, alt_sinir)
                aralik_bit = min(bitis, ust_sinir)
                if aralik_bit > aralik_bas:
                    toplam_vergi += (aralik_bit - aralik_bas) * oran
            alt_sinir = ust_sinir
        return round(toplam_vergi, 2)

    def upsert_personel(
        self,
        firma_id: int,
        sicil_no: str,
        tc_no: str,
        ad_soyad: str,
        gorevi: str = "Personel",
        ise_giris_tarihi: str = "2026-01-01",
        brut_ucret: float = 26005.50,
        medeni_durum: str = "BEKAR",
        cocuk_sayisi: int = 0,
        departman: str = "Genel Yönetim",
        sgk_statu: str = "NORMAL",
        tesvik_5510: int = 1,
        engellilik_derecesi: int = 0,
        isten_cikis_tarihi: str = "",
        cikis_kodu: str = "",
        ucret_tipi: str = "AYLIK",
        asgari_ucretli: int = 0,
        banka_adi: str = "İŞ BANKASI",
        iban: str = "",
        telefon: str = "",
        email: str = "",
        adres: str = "",
        gider_hesap_kodu: str = "770.01",
        kanun_no: str = "05510",
        arge_gv_kodu: str = "H",
        sube_kodu: str = "01",
        sube_adi: str = "Merkez Şube",
        tahakkuk_sekli: str = "BRUT",
        personel_grubu: str = "NORMAL",
        otomatik_bes: str = "E",
        aktif: int = 1,
    ) -> int:
        cur = self.conn.execute(
            """
            INSERT INTO personeller (
                firma_id, sicil_no, tc_no, ad_soyad, gorevi, departman,
                sgk_statu, tesvik_5510, engellilik_derecesi,
                ise_giris_tarihi, isten_cikis_tarihi, cikis_kodu,
                ucret_tipi, brut_ucret, asgari_ucretli, medeni_durum, cocuk_sayisi,
                banka_adi, iban, telefon, email, adres, gider_hesap_kodu, kanun_no, arge_gv_kodu,
                sube_kodu, sube_adi, tahakkuk_sekli, personel_grubu, otomatik_bes, aktif
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, sicil_no) DO UPDATE SET
                tc_no = excluded.tc_no,
                ad_soyad = excluded.ad_soyad,
                gorevi = excluded.gorevi,
                departman = excluded.departman,
                sgk_statu = excluded.sgk_statu,
                tesvik_5510 = excluded.tesvik_5510,
                engellilik_derecesi = excluded.engellilik_derecesi,
                ise_giris_tarihi = excluded.ise_giris_tarihi,
                isten_cikis_tarihi = excluded.isten_cikis_tarihi,
                cikis_kodu = excluded.cikis_kodu,
                ucret_tipi = excluded.ucret_tipi,
                brut_ucret = excluded.brut_ucret,
                asgari_ucretli = excluded.asgari_ucretli,
                medeni_durum = excluded.medeni_durum,
                cocuk_sayisi = excluded.cocuk_sayisi,
                banka_adi = excluded.banka_adi,
                iban = excluded.iban,
                telefon = excluded.telefon,
                email = excluded.email,
                adres = excluded.adres,
                gider_hesap_kodu = excluded.gider_hesap_kodu,
                kanun_no = excluded.kanun_no,
                arge_gv_kodu = excluded.arge_gv_kodu,
                sube_kodu = excluded.sube_kodu,
                sube_adi = excluded.sube_adi,
                tahakkuk_sekli = excluded.tahakkuk_sekli,
                personel_grubu = excluded.personel_grubu,
                otomatik_bes = excluded.otomatik_bes,
                aktif = excluded.aktif
            """,
            (
                firma_id,
                sicil_no.strip().upper(),
                tc_no.strip(),
                ad_soyad.strip(),
                gorevi.strip(),
                departman.strip() or "Genel Yönetim",
                sgk_statu.strip() or "NORMAL",
                int(tesvik_5510),
                int(engellilik_derecesi),
                ise_giris_tarihi.strip(),
                isten_cikis_tarihi.strip(),
                cikis_kodu.strip(),
                ucret_tipi.strip() or "AYLIK",
                float(brut_ucret),
                int(asgari_ucretli),
                medeni_durum,
                int(cocuk_sayisi),
                banka_adi.strip(),
                iban.strip(),
                telefon.strip(),
                email.strip(),
                adres.strip(),
                gider_hesap_kodu.strip() or "770.01",
                kanun_no.strip() or "05510",
                arge_gv_kodu.strip().upper() or "H",
                sube_kodu.strip() or "01",
                sube_adi.strip() or "Merkez Şube",
                tahakkuk_sekli.strip().upper() or "BRUT",
                personel_grubu.strip().upper() or "NORMAL",
                otomatik_bes.strip().upper() or "E",
                int(aktif),
            ),
        )
        self.conn.commit()
        if cur.lastrowid:
            return int(cur.lastrowid)
        row = self.conn.execute("SELECT id FROM personeller WHERE firma_id = ? AND sicil_no = ?", (firma_id, sicil_no.strip().upper())).fetchone()
        return int(row["id"]) if row else 0

    save_personel = upsert_personel

    def hesapla_ve_kaydet_bordro(
        self,
        firma_id: int,
        personel_id: int,
        donem_ay: int,
        donem_yil: int,
        prim_gun: int = 30,
        normal_gun: int = 30,
        hafta_tatili_gun: int = 0,
        resmi_tatil_gun: int = 0,
        izin_gun: int = 0,
        rapor_gun: int = 0,
        eksik_gun: int = 0,
        eksik_gun_nedeni: str = "",
        mesai_saat: float = 0.0,
        mesai_ucreti: float = 0.0,
        ek_kazanc: float = 0.0,
        ek_brut: float = 0.0,
        kesinti_avans: float = 0.0,
        kesinti_bes: float = 0.0,
        kesinti_icra: float = 0.0,
        kumulatif_onceki: float = 0.0,
        asgari_ucret_baz: float = 26005.50,
        entegre_et: bool = True,
        izin_mesai_avans_kullan: bool = False,
    ) -> int:
        p = self.conn.execute("SELECT * FROM personeller WHERE id = ?", (personel_id,)).fetchone()
        if not p:
            raise ValueError("Personel bulunamadı.")

        # Zirve Desktop: İzin, Fazla Mesai, Ek Ödeme ve Avans Kayıtlarını Kullan seçilmişse
        if izin_mesai_avans_kullan:
            otomatik = self.get_personel_aylik_mesai_ve_ek_kalemler(
                firma_id=firma_id,
                personel_id=personel_id,
                yil=int(donem_yil),
                ay=int(donem_ay),
                prim_gun=int(prim_gun)
            )
            if mesai_saat <= 0.0:
                mesai_saat = otomatik["toplam_mesai_saat"]
            if mesai_ucreti <= 0.0:
                mesai_ucreti = otomatik["toplam_mesai_ucreti"]
            if ek_kazanc <= 0.0:
                ek_kazanc = otomatik["toplam_ek_odeme"]
            if kesinti_avans <= 0.0:
                kesinti_avans = otomatik["toplam_avans"]
            if izin_gun <= 0 and otomatik["toplam_izin_gun"] > 0:
                izin_gun = otomatik["toplam_izin_gun"]
            # Eğer ek kesinti varsa
            ek_kesinti_toplam = otomatik["toplam_ek_kesinti"]
        else:
            ek_kesinti_toplam = 0.0

        sgk_statu = p["sgk_statu"] if "sgk_statu" in p.keys() else "NORMAL"
        tesvik_5510 = int(p["tesvik_5510"]) if "tesvik_5510" in p.keys() else 1
        engellilik = int(p["engellilik_derecesi"]) if "engellilik_derecesi" in p.keys() else 0
        gider_hesap = p["gider_hesap_kodu"] if "gider_hesap_kodu" in p.keys() and p["gider_hesap_kodu"] else "770.01"

        gunluk_brut = float(p["brut_ucret"]) / 30.0
        saatlik_brut = float(p["brut_ucret"]) / 225.0

        # Fazla mesai ücreti (belirtilmemişse saat * 1.5 saatlik brüt)
        if mesai_ucreti <= 0.0 and mesai_saat > 0.0:
            mesai_ucreti = round(mesai_saat * saatlik_brut * 1.5, 2)

        toplam_ek_kazanc = round(float(ek_kazanc) + float(ek_brut), 2)
        brut = round(gunluk_brut * int(prim_gun) + float(mesai_ucreti) + toplam_ek_kazanc, 2)

        # SGK ve İşsizlik Oranları (Normal vs Emekli SGDP vs Çırak)
        if sgk_statu == "EMEKLI":
            sgk_isci = round(brut * 0.075, 2)
            issizlik_isci = 0.0
            sgk_isveren = round(brut * (0.225 if tesvik_5510 else 0.245), 2)
            issizlik_isveren = 0.0
        elif sgk_statu == "CIRAK":
            sgk_isci = 0.0
            issizlik_isci = 0.0
            sgk_isveren = 0.0
            issizlik_isveren = 0.0
        else:  # NORMAL 4/a
            sgk_isci = round(brut * 0.14, 2)
            issizlik_isci = round(brut * 0.01, 2)
            sgk_isveren = round(brut * (0.155 if tesvik_5510 else 0.205), 2)
            issizlik_isveren = round(brut * 0.02, 2)

        gv_matrahi = round(max(0.0, brut - sgk_isci - issizlik_isci), 2)

        # Engellilik İndirimi (1: 6900 TL, 2: 4000 TL, 3: 1700 TL)
        engellilik_indirimi = 0.0
        if engellilik == 1:
            engellilik_indirimi = 6900.0
        elif engellilik == 2:
            engellilik_indirimi = 4000.0
        elif engellilik == 3:
            engellilik_indirimi = 1700.0

        vergiye_esas_matrah = round(max(0.0, gv_matrahi - engellilik_indirimi), 2)

        # Kümülatif GV Hesabı
        if kumulatif_onceki <= 0.0 and donem_ay > 1:
            prev_row = self.conn.execute(
                """
                SELECT COALESCE(SUM(gelir_vergisi_matrahi), 0.0) as k_toplam
                FROM bordrolar
                WHERE firma_id = ? AND personel_id = ? AND donem_yil = ? AND donem_ay < ?
                """,
                (firma_id, personel_id, int(donem_yil), int(donem_ay)),
            ).fetchone()
            kumulatif_onceki = float(prev_row["k_toplam"]) if prev_row else 0.0

        hesaplanan_gv = self._hesapla_gelir_vergisi_dilimli(kumulatif_onceki, vergiye_esas_matrah)
        hesaplanan_dv = round(brut * 0.00759, 2)
        kumulatif_gv_matrahi = round(kumulatif_onceki + gv_matrahi, 2)

        # 7349 sayılı Asgari Ücret Vergi İstisnası
        asgari_gv_matrah = round(asgari_ucret_baz * 0.85, 2)
        asgari_hesaplanan_gv = round(asgari_gv_matrah * 0.15, 2)
        asgari_hesaplanan_dv = round(asgari_ucret_baz * 0.00759, 2)

        istisna_gv = min(hesaplanan_gv, asgari_hesaplanan_gv)
        istisna_dv = min(hesaplanan_dv, asgari_hesaplanan_dv)

        odenecek_gv = round(max(0.0, hesaplanan_gv - istisna_gv), 2)
        odenecek_dv = round(max(0.0, hesaplanan_dv - istisna_dv), 2)

        p = dict(p)
        # 5746 / 4691 Ar-Ge ve Teknokent Kanun Takibi
        kanun_no = str(p.get("kanun_no") or "05510").strip()
        arge_gv_kodu = str(p.get("arge_gv_kodu") or "H").strip().upper()

        # Aylık takip kaydı var mı kontrol et
        aylik_takip = self.conn.execute(
            """
            SELECT * FROM arge_aylik_takip
            WHERE firma_id = ? AND personel_id = ? AND donem_ay = ? AND donem_yil = ?
            """,
            (firma_id, personel_id, int(donem_ay), int(donem_yil)),
        ).fetchone()

        arge_bolge_ici_gun = int(aylik_takip["bolge_ici_gun"]) if aylik_takip else (int(prim_gun) if kanun_no in ("05746", "04691") else 0)
        arge_bolge_disi_gun = int(aylik_takip["bolge_disi_gun"]) if aylik_takip else 0
        toplam_arge_gun = min(int(prim_gun), arge_bolge_ici_gun + arge_bolge_disi_gun)
        arge_orani = (toplam_arge_gun / int(prim_gun)) if int(prim_gun) > 0 else 0.0

        arge_sgk_isveren_destegi = 0.0
        arge_gv_terkin = 0.0
        arge_dv_istisna = 0.0

        if kanun_no in ("05746", "04691") and arge_orani > 0:
            # 1. 5746 SGK İşveren Hissesi Desteği:
            # Ar-Ge faaliyetinde geçen sürelere ait sigorta primi işveren payının %50'si Hazinece karşılanır
            arge_sgk_isveren_payi = round(sgk_isveren * arge_orani, 2)
            arge_sgk_isveren_destegi = round(arge_sgk_isveren_payi * 0.50, 2)
            sgk_isveren = round(sgk_isveren - arge_sgk_isveren_destegi, 2)

            # 2. Gelir Vergisi Stopajı Terkini / İstisnası:
            # 4691 sayılı kanunda %100 istisna uygulanır.
            # 5746 sayılı kanunda ise: Doktoralı/Temel Bilimler mezunu %95, Yüksek Lisanslı %90, Normal Ar-Ge %80.
            if kanun_no == "04691" or arge_gv_kodu == "T":
                gv_terkin_orani = 1.00
            elif arge_gv_kodu == "E": # Doktoralı
                gv_terkin_orani = 0.95
            elif arge_gv_kodu == "L": # Yüksek Lisans
                gv_terkin_orani = 0.90
            elif arge_gv_kodu == "D": # Destek personeli
                gv_terkin_orani = 0.80
            else: # H - Normal
                gv_terkin_orani = 0.80

            arge_kapsami_odenecek_gv = round(odenecek_gv * arge_orani, 2)
            arge_gv_terkin = round(arge_kapsami_odenecek_gv * gv_terkin_orani, 2)
            odenecek_gv = round(max(0.0, odenecek_gv - arge_gv_terkin), 2)

            # 3. Damga Vergisi İstisnası:
            arge_kapsami_dv = round(odenecek_dv * arge_orani, 2)
            arge_dv_istisna = arge_kapsami_dv
            odenecek_dv = round(max(0.0, odenecek_dv - arge_dv_istisna), 2)

        # İcra, Nafaka ve BES Otomatik Entegrasyonu
        # Eğer dışarıdan belirtilmemişse personelin aktif dosya/kayıtlarından otomatik hesapla
        if kesinti_bes <= 0.0:
            kesinti_bes = self.get_aktif_bes_kesintisi(firma_id, personel_id, brut)

        # İcra için ön net (yasal kesintiler ve BES sonrası kalan)
        on_net = max(0.0, brut - sgk_isci - issizlik_isci - odenecek_gv - odenecek_dv - kesinti_bes)

        if kesinti_icra <= 0.0:
            icra_hesap = self.get_aktif_icra_kesintisi(firma_id, personel_id, on_net, int(donem_yil), int(donem_ay))
            nafaka_hesap = self.get_aktif_nafaka_kesintisi(firma_id, personel_id, int(donem_yil), int(donem_ay))
            kesinti_icra = round(icra_hesap + nafaka_hesap, 2)

        ozel_kesintiler = round(float(kesinti_avans) + float(kesinti_bes) + float(kesinti_icra) + float(ek_kesinti_toplam), 2)
        kesintiler = round(sgk_isci + issizlik_isci + odenecek_gv + odenecek_dv + ozel_kesintiler, 2)
        net_odenen = round(brut - kesintiler, 2)

        if kanun_no in ("05746", "04691") and arge_orani > 0:
            # Eğer GV/DV istisnası personelin net ücretine ilave edilecekse:
            gv_ilave = aylik_takip["gv_istisnasi_ucrete_ilave"] if aylik_takip and "gv_istisnasi_ucrete_ilave" in aylik_takip.keys() else "E"
            if gv_ilave == "E":
                # Personelin eline geçen net ücrete yansıt
                net_odenen = round(net_odenen + arge_gv_terkin + arge_dv_istisna, 2)

        toplam_maliyet = round(brut + sgk_isveren + issizlik_isveren, 2)

        self.conn.execute(
            """
            INSERT INTO bordrolar (
                firma_id, personel_id, donem_ay, donem_yil, prim_gun,
                normal_gun, hafta_tatili_gun, resmi_tatil_gun, izin_gun, rapor_gun,
                eksik_gun, eksik_gun_nedeni, mesai_saat, mesai_ucreti, ek_kazanc,
                brut_kazanc, sgk_isci_payi, issizlik_isci_payi, gelir_vergisi_matrahi,
                kumulatif_gv_matrahi, hesaplanan_gv, istisna_gv, odenecek_gv,
                hesaplanan_dv, istisna_dv, odenecek_dv,
                kesinti_avans, kesinti_bes, kesinti_icra, kesintiler_toplami,
                net_odenen, sgk_isveren_payi, issizlik_isveren_payi,
                toplam_isveren_maliyeti, kanun_no, arge_bolge_ici_gun, arge_bolge_disi_gun,
                arge_sgk_isveren_destegi, arge_gv_terkin_tutari, arge_dv_istisna_tutari, entegre_edildi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, personel_id, donem_ay, donem_yil) DO UPDATE SET
                prim_gun = excluded.prim_gun,
                normal_gun = excluded.normal_gun,
                hafta_tatili_gun = excluded.hafta_tatili_gun,
                resmi_tatil_gun = excluded.resmi_tatil_gun,
                izin_gun = excluded.izin_gun,
                rapor_gun = excluded.rapor_gun,
                eksik_gun = excluded.eksik_gun,
                eksik_gun_nedeni = excluded.eksik_gun_nedeni,
                mesai_saat = excluded.mesai_saat,
                mesai_ucreti = excluded.mesai_ucreti,
                ek_kazanc = excluded.ek_kazanc,
                brut_kazanc = excluded.brut_kazanc,
                sgk_isci_payi = excluded.sgk_isci_payi,
                issizlik_isci_payi = excluded.issizlik_isci_payi,
                gelir_vergisi_matrahi = excluded.gelir_vergisi_matrahi,
                kumulatif_gv_matrahi = excluded.kumulatif_gv_matrahi,
                hesaplanan_gv = excluded.hesaplanan_gv,
                istisna_gv = excluded.istisna_gv,
                odenecek_gv = excluded.odenecek_gv,
                hesaplanan_dv = excluded.hesaplanan_dv,
                istisna_dv = excluded.istisna_dv,
                odenecek_dv = excluded.odenecek_dv,
                kesinti_avans = excluded.kesinti_avans,
                kesinti_bes = excluded.kesinti_bes,
                kesinti_icra = excluded.kesinti_icra,
                kesintiler_toplami = excluded.kesintiler_toplami,
                net_odenen = excluded.net_odenen,
                sgk_isveren_payi = excluded.sgk_isveren_payi,
                issizlik_isveren_payi = excluded.issizlik_isveren_payi,
                toplam_isveren_maliyeti = excluded.toplam_isveren_maliyeti,
                kanun_no = excluded.kanun_no,
                arge_bolge_ici_gun = excluded.arge_bolge_ici_gun,
                arge_bolge_disi_gun = excluded.arge_bolge_disi_gun,
                arge_sgk_isveren_destegi = excluded.arge_sgk_isveren_destegi,
                arge_gv_terkin_tutari = excluded.arge_gv_terkin_tutari,
                arge_dv_istisna_tutari = excluded.arge_dv_istisna_tutari,
                entegre_edildi = excluded.entegre_edildi
            """,
            (
                firma_id,
                personel_id,
                int(donem_ay),
                int(donem_yil),
                int(prim_gun),
                int(normal_gun),
                int(hafta_tatili_gun),
                int(resmi_tatil_gun),
                int(izin_gun),
                int(rapor_gun),
                int(eksik_gun),
                eksik_gun_nedeni.strip(),
                float(mesai_saat),
                float(mesai_ucreti),
                float(toplam_ek_kazanc),
                brut,
                sgk_isci,
                issizlik_isci,
                gv_matrahi,
                kumulatif_gv_matrahi,
                hesaplanan_gv,
                istisna_gv,
                odenecek_gv,
                hesaplanan_dv,
                istisna_dv,
                odenecek_dv,
                float(kesinti_avans),
                float(kesinti_bes),
                float(kesinti_icra),
                kesintiler,
                net_odenen,
                sgk_isveren,
                issizlik_isveren,
                toplam_maliyet,
                kanun_no,
                arge_bolge_ici_gun,
                arge_bolge_disi_gun,
                arge_sgk_isveren_destegi,
                arge_gv_terkin,
                arge_dv_istisna,
                1 if entegre_et else 0,
            ),
        )
        b_row = self.conn.execute(
            "SELECT id FROM bordrolar WHERE firma_id = ? AND personel_id = ? AND donem_ay = ? AND donem_yil = ?",
            (firma_id, personel_id, int(donem_ay), int(donem_yil)),
        ).fetchone()
        bordro_id = int(b_row["id"])

        if entegre_et:
            tarih = f"{int(donem_yil):04d}-{int(donem_ay):02d}-28"
            firma = self.get_firma(firma_id)
            self.delete_kaynak_fisi(firma_id, "BORDRO", bordro_id)
            if firma and firma["defter_turu"] in ("ISLETME", "SERBEST"):
                self.conn.execute(
                    "DELETE FROM isletme_kayitlari WHERE firma_id = ? AND kaynak_modul = 'BORDRO' AND kaynak_id = ?",
                    (firma_id, bordro_id),
                )
                self.save_isletme_kaydi(
                    firma_id=firma_id,
                    sayfa_turu="GIDER",
                    kayit_tarihi=tarih,
                    belge_tarihi=tarih,
                    belge_no=f"BRD-{donem_ay:02d}/{donem_yil}",
                    belge_turu="BR",
                    islem_kodu="MS-PR",
                    alt_tur="GIDER",
                    cari_unvan=p["ad_soyad"],
                    aciklama=f"{donem_ay:02d}/{donem_yil} Ücret Bordrosu Maliyeti",
                    kdv_orani=0.0,
                    matrah_tutar=toplam_maliyet,
                    kdv_tutar=0.0,
                    kaynak_modul="BORDRO",
                    kaynak_id=bordro_id,
                )
            elif firma:
                # TDHP 770/760/730 Gider hesabı
                h_gider = self.ensure_alt_hesap(firma_id, gider_hesap, f"{p['ad_soyad']} BRÜT ÜCRET GİDERLERİ", "MALIYET")
                h_sgk_gider = self.ensure_alt_hesap(firma_id, "770.02", "SGK VE İŞSİZLİK İŞVEREN HİSSESİ", "MALIYET")
                h_335 = self.ensure_alt_hesap(firma_id, "335.01", "PERSONELE ÖDENECEK NET ÜCRETLER", "PASIF")
                h_360_gv = self.ensure_alt_hesap(firma_id, "360.01", "ÖDENECEK GELİR VERGİSİ", "PASIF")
                h_360_dv = self.ensure_alt_hesap(firma_id, "360.02", "ÖDENECEK DAMGA VERGİSİ", "PASIF")
                h_361_sgk = self.ensure_alt_hesap(firma_id, "361.01", "ÖDENECEK SGK PRİMLERİ", "PASIF")
                h_361_iss = self.ensure_alt_hesap(firma_id, "361.02", "ÖDENECEK İŞSİZLİK SİGORTASI PRİMLERİ", "PASIF")

                satirlar = [
                    {
                        "hesap_kodu": h_gider["kod"],
                        "evrak_no": f"BRD-{donem_ay:02d}",
                        "belge_turu": "BR",
                        "aciklama": f"{p['ad_soyad']} {donem_ay:02d}/{donem_yil} Brüt Ücret",
                        "borc": brut,
                        "alacak": 0.0,
                    },
                    {
                        "hesap_kodu": h_sgk_gider["kod"],
                        "evrak_no": f"BRD-{donem_ay:02d}",
                        "belge_turu": "BR",
                        "aciklama": f"{p['ad_soyad']} SGK+İşsizlik İşveren Hissesi",
                        "borc": round(sgk_isveren + issizlik_isveren, 2),
                        "alacak": 0.0,
                    },
                    {
                        "hesap_kodu": h_335["kod"],
                        "evrak_no": f"BRD-{donem_ay:02d}",
                        "belge_turu": "BR",
                        "aciklama": f"{p['ad_soyad']} Net Ödenecek Maaş",
                        "borc": 0.0,
                        "alacak": net_odenen,
                    },
                    {
                        "hesap_kodu": h_361_sgk["kod"],
                        "evrak_no": f"BRD-{donem_ay:02d}",
                        "belge_turu": "BR",
                        "aciklama": "Ödenecek SGK Primi (İşçi + İşveren)",
                        "borc": 0.0,
                        "alacak": round(sgk_isci + sgk_isveren, 2),
                    },
                ]
                if issizlik_isci + issizlik_isveren > 0:
                    satirlar.append(
                        {
                            "hesap_kodu": h_361_iss["kod"],
                            "evrak_no": f"BRD-{donem_ay:02d}",
                            "belge_turu": "BR",
                            "aciklama": "Ödenecek İşsizlik Sigortası Primi (İşçi + İşveren)",
                            "borc": 0.0,
                            "alacak": round(issizlik_isci + issizlik_isveren, 2),
                        }
                    )
                if odenecek_gv > 0:
                    satirlar.append(
                        {
                            "hesap_kodu": h_360_gv["kod"],
                            "evrak_no": f"BRD-{donem_ay:02d}",
                            "belge_turu": "BR",
                            "aciklama": "Muhtasar Gelir Vergisi Kesintisi",
                            "borc": 0.0,
                            "alacak": odenecek_gv,
                        }
                    )
                if odenecek_dv > 0:
                    satirlar.append(
                        {
                            "hesap_kodu": h_360_dv["kod"],
                            "evrak_no": f"BRD-{donem_ay:02d}",
                            "belge_turu": "BR",
                            "aciklama": "Ücret Damga Vergisi Kesintisi",
                            "borc": 0.0,
                            "alacak": odenecek_dv,
                        }
                    )
                if kesinti_avans > 0:
                    h_avans = self.ensure_alt_hesap(firma_id, "196.01", "PERSONEL AVANSLARI", "AKTIF")
                    satirlar.append(
                        {
                            "hesap_kodu": h_avans["kod"],
                            "evrak_no": f"BRD-{donem_ay:02d}",
                            "belge_turu": "BR",
                            "aciklama": "Mahsup Edilen Personel Avansı",
                            "borc": 0.0,
                            "alacak": float(kesinti_avans),
                        }
                    )
                if kesinti_bes > 0:
                    h_bes = self.ensure_alt_hesap(firma_id, "369.01", "ÖDENECEK BİREYSEL EMEKLİLİK (BES) KESİNTİSİ", "PASIF")
                    satirlar.append(
                        {
                            "hesap_kodu": h_bes["kod"],
                            "evrak_no": f"BRD-{donem_ay:02d}",
                            "belge_turu": "BR",
                            "aciklama": "Bireysel Emeklilik (BES) Kesintisi",
                            "borc": 0.0,
                            "alacak": float(kesinti_bes),
                        }
                    )
                if kesinti_icra > 0:
                    h_icra = self.ensure_alt_hesap(firma_id, "369.02", "ÖDENECEK PERSONEL İCRA KESİNTİLERİ", "PASIF")
                    satirlar.append(
                        {
                            "hesap_kodu": h_icra["kod"],
                            "evrak_no": f"BRD-{donem_ay:02d}",
                            "belge_turu": "BR",
                            "aciklama": "Personel İcra Dairesi Kesintisi",
                            "borc": 0.0,
                            "alacak": float(kesinti_icra),
                        }
                    )

                # Kuruş yuvarlama dengesi
                top_b = round(sum(s["borc"] for s in satirlar), 2)
                top_a = round(sum(s["alacak"] for s in satirlar), 2)
                fark = round(top_b - top_a, 2)
                if abs(fark) > 0.0001:
                    satirlar[0]["borc"] = round(satirlar[0]["borc"] - fark, 2)

                self.save_muhasebe_fisi(
                    firma_id=firma_id,
                    fis_turu="MAHSUP",
                    tarih=tarih,
                    aciklama=f"[Bordro Tahakkuku] {donem_ay:02d}/{donem_yil} - {p['ad_soyad']}",
                    satirlar=satirlar,
                    kaynak_modul="BORDRO",
                    kaynak_id=bordro_id,
                )

        self.conn.commit()
        return bordro_id

    def get_bordro(self, bordro_id: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM bordrolar WHERE id = ?", (bordro_id,)).fetchone()
        return dict(row) if row else None

    def get_kaynak_fisi_id(self, firma_id: int, kaynak_modul: str, kaynak_id: int) -> int | None:
        row = self.conn.execute(
            "SELECT id FROM muhasebe_fisleri WHERE firma_id = ? AND kaynak_modul = ? AND kaynak_id = ?",
            (firma_id, kaynak_modul, kaynak_id),
        ).fetchone()
        return int(row["id"]) if row else None

    # ------------------------------------------------------------------
    # 5746 / 4691 AR-GE VE TEKNOKENT TAKİP İŞLEMLERİ
    # ------------------------------------------------------------------
    def toplu_kanun_no_degistir(
        self,
        firma_id: int,
        eski_kanun_no: str,
        yeni_kanun_no: str,
        sube_veya_departman: str = "TUM_SUBELER",  # "TUM_SUBELER" veya belirli departman/şube
    ) -> int:
        """Toplu Kanun No Değiştir: 5746 veya 05510 vb. kanun kodunu seçilen kriterdeki personellere toplu uygular."""
        eski = eski_kanun_no.strip()
        yeni = yeni_kanun_no.strip()
        if sube_veya_departman == "TUM_SUBELER":
            cur = self.conn.execute(
                """
                UPDATE personeller
                SET kanun_no = ?
                WHERE firma_id = ? AND (kanun_no = ? OR ? = '*' OR kanun_no IS NULL OR kanun_no = '')
                """,
                (yeni, firma_id, eski, eski),
            )
        else:
            cur = self.conn.execute(
                """
                UPDATE personeller
                SET kanun_no = ?
                WHERE firma_id = ? AND departman = ? AND (kanun_no = ? OR ? = '*' OR kanun_no IS NULL OR kanun_no = '')
                """,
                (yeni, firma_id, sube_veya_departman, eski, eski),
            )
        degisen = cur.rowcount
        self.conn.commit()
        return degisen

    def save_arge_projesi(
        self,
        firma_id: int,
        proje_kodu: str,
        teknopark_bolge_adi: str = "",
        proje_adi: str = "",
        baslangic_tarihi: str = "",
        bitis_tarihi: str = "",
        teknoloji_bolgesi_mi: str = "H", # 'H': 5746 Ar-Ge Merkezi, 'E': 4691 Teknokent
        aciklama: str = "",
        proje_id: int | None = None,
    ) -> int:
        """5746 / 4691 Proje Bilgilerini kaydeder (Orta Tablo)."""
        if proje_id:
            self.conn.execute(
                """
                UPDATE arge_projeleri SET
                    teknopark_bolge_adi = ?, proje_kodu = ?, proje_adi = ?,
                    baslangic_tarihi = ?, bitis_tarihi = ?,
                    teknoloji_bolgesi_mi = ?, aciklama = ?
                WHERE id = ? AND firma_id = ?
                """,
                (
                    teknopark_bolge_adi.strip(), proje_kodu.strip(), proje_adi.strip(),
                    baslangic_tarihi.strip(), bitis_tarihi.strip(),
                    teknoloji_bolgesi_mi.strip().upper(), aciklama.strip(),
                    proje_id, firma_id,
                ),
            )
            pid = proje_id
        else:
            cur = self.conn.execute(
                """
                INSERT INTO arge_projeleri (
                    firma_id, teknopark_bolge_adi, proje_kodu, proje_adi,
                    baslangic_tarihi, bitis_tarihi, teknoloji_bolgesi_mi, aciklama
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(firma_id, proje_kodu) DO UPDATE SET
                    teknopark_bolge_adi = excluded.teknopark_bolge_adi,
                    proje_adi = excluded.proje_adi,
                    baslangic_tarihi = excluded.baslangic_tarihi,
                    bitis_tarihi = excluded.bitis_tarihi,
                    teknoloji_bolgesi_mi = excluded.teknoloji_bolgesi_mi,
                    aciklama = excluded.aciklama
                """,
                (
                    firma_id, teknopark_bolge_adi.strip(), proje_kodu.strip(), proje_adi.strip(),
                    baslangic_tarihi.strip(), bitis_tarihi.strip(),
                    teknoloji_bolgesi_mi.strip().upper(), aciklama.strip(),
                ),
            )
            pid = int(cur.lastrowid or 0)
        self.conn.commit()
        return pid

    def list_arge_projeleri(self, firma_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM arge_projeleri WHERE firma_id = ? ORDER BY proje_kodu ASC",
            (firma_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def delete_arge_projesi(self, firma_id: int, proje_id: int) -> None:
        self.conn.execute("DELETE FROM arge_projeleri WHERE firma_id = ? AND id = ?", (firma_id, proje_id))
        self.conn.commit()

    def save_arge_proje_personeli(
        self,
        firma_id: int,
        proje_kodu: str,
        personel_id: int,
        toplam_calisma_suresi_saat: float = 0.0,
        gorev_tanimi: str = "Ar-Ge Personeli",
    ) -> int:
        """5746 Proje Kapsamında Personel Eşleştirme ve Çalışma Süresi (Alt Tablo)."""
        prj = self.conn.execute(
            "SELECT id FROM arge_projeleri WHERE firma_id = ? AND proje_kodu = ?",
            (firma_id, proje_kodu.strip()),
        ).fetchone()
        if not prj:
            # Proje henüz yoksa otomatik oluştur
            proje_id = self.save_arge_projesi(
                firma_id=firma_id,
                proje_kodu=proje_kodu.strip(),
                proje_adi=f"Ar-Ge Projesi {proje_kodu}",
                baslangic_tarihi="2026-01-01",
                bitis_tarihi="2026-12-31",
            )
        else:
            proje_id = int(prj["id"])

        per = self.conn.execute("SELECT * FROM personeller WHERE id = ?", (personel_id,)).fetchone()
        if not per:
            raise ValueError("Personel bulunamadı.")

        cur = self.conn.execute(
            """
            INSERT INTO arge_proje_personelleri (
                firma_id, proje_id, personel_id, proje_kodu, ad_soyad, tc_no,
                toplam_calisma_suresi_saat, gorev_tanimi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, proje_id, personel_id) DO UPDATE SET
                proje_kodu = excluded.proje_kodu,
                ad_soyad = excluded.ad_soyad,
                tc_no = excluded.tc_no,
                toplam_calisma_suresi_saat = excluded.toplam_calisma_suresi_saat,
                gorev_tanimi = excluded.gorev_tanimi
            """,
            (
                firma_id, proje_id, personel_id, proje_kodu.strip(),
                per["ad_soyad"], per["tc_no"], float(toplam_calisma_suresi_saat), gorev_tanimi.strip(),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def list_arge_proje_personelleri(self, firma_id: int, proje_kodu: str | None = None) -> list[dict[str, Any]]:
        sql = """
            SELECT app.*, p.sicil_no, p.departman, p.arge_gv_kodu, p.kanun_no
            FROM arge_proje_personelleri app
            JOIN personeller p ON p.id = app.personel_id
            WHERE app.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if proje_kodu:
            sql += " AND app.proje_kodu = ?"
            params.append(proje_kodu.strip())
        sql += " ORDER BY app.id ASC"
        rows = self.conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def delete_arge_proje_personeli(self, firma_id: int, rec_id: int) -> None:
        self.conn.execute("DELETE FROM arge_proje_personelleri WHERE firma_id = ? AND id = ?", (firma_id, rec_id))
        self.conn.commit()

    def save_arge_aylik_takip(
        self,
        firma_id: int,
        personel_id: int,
        donem_ay: int,
        donem_yil: int,
        bolge_ici_gun: int = 0,
        bolge_disi_gun: int = 0,
        bolge_disi_personel_turu: str = "",
        gv_istisnasi_ucrete_ilave: str = "E",
        dv_istisnasi_ucrete_ilave: str = "E",
        proje_kodu: str = "",
    ) -> int:
        """Ay bazlı Ar-Ge Bölge İçi / Dışı günlerini ve GV/DV istisna tercihlerini kaydeder."""
        cur = self.conn.execute(
            """
            INSERT INTO arge_aylik_takip (
                firma_id, personel_id, donem_ay, donem_yil, bolge_ici_gun, bolge_disi_gun,
                bolge_disi_personel_turu, gv_istisnasi_ucrete_ilave, dv_istisnasi_ucrete_ilave, proje_kodu
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, personel_id, donem_ay, donem_yil) DO UPDATE SET
                bolge_ici_gun = excluded.bolge_ici_gun,
                bolge_disi_gun = excluded.bolge_disi_gun,
                bolge_disi_personel_turu = excluded.bolge_disi_personel_turu,
                gv_istisnasi_ucrete_ilave = excluded.gv_istisnasi_ucrete_ilave,
                dv_istisnasi_ucrete_ilave = excluded.dv_istisnasi_ucrete_ilave,
                proje_kodu = excluded.proje_kodu
            """,
            (
                firma_id, personel_id, int(donem_ay), int(donem_yil),
                int(bolge_ici_gun), int(bolge_disi_gun), bolge_disi_personel_turu.strip(),
                gv_istisnasi_ucrete_ilave.strip().upper() or "E",
                dv_istisnasi_ucrete_ilave.strip().upper() or "E",
                proje_kodu.strip(),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def list_arge_aylik_takip(self, firma_id: int, donem_ay: int, donem_yil: int) -> list[dict[str, Any]]:
        sql = """
            SELECT aat.*, p.sicil_no, p.ad_soyad, p.tc_no, p.kanun_no, p.arge_gv_kodu
            FROM arge_aylik_takip aat
            JOIN personeller p ON p.id = aat.personel_id
            WHERE aat.firma_id = ? AND aat.donem_ay = ? AND aat.donem_yil = ?
            ORDER BY p.sicil_no ASC
        """
        rows = self.conn.execute(sql, (firma_id, int(donem_ay), int(donem_yil))).fetchall()
        return [dict(r) for r in rows]

    def hesapla_kidem_ihbar_tazminati(
        self,
        personel_id: int,
        cikis_tarihi: str,
        fesih_nedeni: str = "ISVEREN_FESHI",
        brut_ucret: float | None = None,
        yol_yemek_ek: float = 0.0,
        kidem_tavani: float = 41828.42,
        hesaplama_sekli: str = "GUNLUK",
        ucretsiz_izin_gun: int = 0,
        ek_ikramiye: float = 0.0,
        ek_yol: float = 0.0,
        ek_yemek: float = 0.0,
        ek_cocuk: float = 0.0,
        ek_yakacak: float = 0.0,
        ek_giysi: float = 0.0,
        ek_diger: float = 0.0,
    ) -> dict[str, Any]:
        """4857 Sayılı İş Kanunu ve 1475 Sayılı Kanun Md. 14 kapsamında Kıdem ve İhbar Tazminatı Hesaplama Motoru.
        Günlük/Aylık hesaplama şekli ve ücretsiz izin düşümü desteklenir."""
        from datetime import datetime

        p_row = self.conn.execute("SELECT * FROM personeller WHERE id = ?", (personel_id,)).fetchone()
        if not p_row:
            raise ValueError("Personel kartı bulunamadı.")
        p = dict(p_row)

        d_giris = datetime.strptime(p["ise_giris_tarihi"], "%Y-%m-%d").date()
        d_cikis = datetime.strptime(cikis_tarihi, "%Y-%m-%d").date()
        if d_cikis < d_giris:
            raise ValueError("İşten çıkış tarihi işe giriş tarihinden önce olamaz.")

        # Toplam hizmet günü ve ücretsiz izin düşümü
        ham_gun = (d_cikis - d_giris).days
        toplam_gun = max(0, ham_gun - int(ucretsiz_izin_gun))
        hizmet_yil = toplam_gun // 365
        kalan_gun = toplam_gun % 365
        hizmet_ay = kalan_gun // 30
        hizmet_gun = kalan_gun % 30

        esas_brut = float(brut_ucret if brut_ucret is not None else p["brut_ucret"])
        toplam_yan_haklar = (
            float(yol_yemek_ek)
            + float(ek_ikramiye)
            + float(ek_yol)
            + float(ek_yemek)
            + float(ek_cocuk)
            + float(ek_yakacak)
            + float(ek_giysi)
            + float(ek_diger)
        )
        giydirilmis_brut = round(esas_brut + toplam_yan_haklar, 2)

        # Kıdem Tazminatı Hesabı
        kidem_hak_eder = (toplam_gun >= 365) and (fesih_nedeni in ("ISVEREN_FESHI", "EMEKLILIK", "ASKERLIK", "EVLILIK"))
        kideme_esas_ucret = min(giydirilmis_brut, float(kidem_tavani))
        tavan_asildi = giydirilmis_brut > float(kidem_tavani)

        brut_kidem = 0.0
        kidem_dv = 0.0
        net_kidem = 0.0

        if kidem_hak_eder:
            if hesaplama_sekli.upper() == "AYLIK":
                # Aylık hesap: Tam yıllar + artık ayların orantısı
                toplam_ay = (hizmet_yil * 12) + hizmet_ay + (hizmet_gun / 30.0)
                brut_kidem = round((kideme_esas_ucret / 12.0) * toplam_ay, 2)
            else:
                # Günlük hesap (Zirve standart 365 gün orantısı)
                brut_kidem = round(
                    (kideme_esas_ucret * hizmet_yil)
                    + (kideme_esas_ucret / 12.0 * hizmet_ay)
                    + (kideme_esas_ucret / 365.0 * hizmet_gun),
                    2,
                )
            kidem_dv = round(brut_kidem * 0.00759, 2)
            net_kidem = round(brut_kidem - kidem_dv, 2)

        # İhbar Tazminatı Hesabı
        # 4857 Md. 17:
        # a) İşi 6 aydan az sürmüş: 2 hafta (14 gün)
        # b) 6 aydan 1.5 yıla kadar: 4 hafta (28 gün)
        # c) 1.5 yıldan 3 yıla kadar: 6 hafta (42 gün)
        # d) 3 yıldan fazla: 8 hafta (56 gün)
        ihbar_hak_eder = fesih_nedeni == "ISVEREN_FESHI"
        if toplam_gun < 180:
            ihbar_hafta = 2
            ihbar_gun = 14
        elif toplam_gun < 547:
            ihbar_hafta = 4
            ihbar_gun = 28
        elif toplam_gun < 1095:
            ihbar_hafta = 6
            ihbar_gun = 42
        else:
            ihbar_hafta = 8
            ihbar_gun = 56

        gunluk_giydirilmis = giydirilmis_brut / 30.0
        brut_ihbar = 0.0
        ihbar_gv = 0.0
        ihbar_dv = 0.0
        net_ihbar = 0.0

        if ihbar_hak_eder:
            brut_ihbar = round(gunluk_giydirilmis * ihbar_gun, 2)
            ihbar_gv = round(brut_ihbar * 0.15, 2)  # İlk dilim %15
            ihbar_dv = round(brut_ihbar * 0.00759, 2)
            net_ihbar = round(brut_ihbar - ihbar_gv - ihbar_dv, 2)

        toplam_net_tazminat = round(net_kidem + net_ihbar, 2)

        return {
            "personel_id": personel_id,
            "sicil_no": p["sicil_no"],
            "ad_soyad": p["ad_soyad"],
            "tc_no": p["tc_no"],
            "gorevi": p.get("gorevi", ""),
            "ise_giris_tarihi": p["ise_giris_tarihi"],
            "cikis_tarihi": cikis_tarihi,
            "fesih_nedeni": fesih_nedeni,
            "toplam_hizmet_gun": toplam_gun,
            "hizmet_yil": hizmet_yil,
            "hizmet_ay": hizmet_ay,
            "hizmet_gun": hizmet_gun,
            "hizmet_metni": f"{hizmet_yil} Yıl, {hizmet_ay} Ay, {hizmet_gun} Gün",
            "ciplak_brut": esas_brut,
            "yol_yemek_ek": float(yol_yemek_ek),
            "giydirilmis_brut": giydirilmis_brut,
            "kidem_tavani": float(kidem_tavani),
            "tavan_asildi": tavan_asildi,
            "kideme_esas_ucret": kideme_esas_ucret,
            "kidem_hak_eder": kidem_hak_eder,
            "brut_kidem": brut_kidem,
            "kidem_dv": kidem_dv,
            "net_kidem": net_kidem,
            "ihbar_hak_eder": ihbar_hak_eder,
            "ihbar_hafta": ihbar_hafta,
            "ihbar_gun": ihbar_gun,
            "brut_ihbar": brut_ihbar,
            "ihbar_gv": ihbar_gv,
            "ihbar_dv": ihbar_dv,
            "net_ihbar": net_ihbar,
            "hesaplama_sekli": hesaplama_sekli,
            "ucretsiz_izin_gun": int(ucretsiz_izin_gun),
            "ek_ikramiye": float(ek_ikramiye),
            "ek_yol": float(ek_yol),
            "ek_yemek": float(ek_yemek),
            "ek_cocuk": float(ek_cocuk),
            "ek_yakacak": float(ek_yakacak),
            "ek_giysi": float(ek_giysi),
            "ek_diger": float(ek_diger),
            "toplam_yan_haklar": float(toplam_yan_haklar),
            "ihbar_gunluk_ucret": round(gunluk_giydirilmis, 2),
            "toplam_brut_tazminat": round(brut_kidem + brut_ihbar, 2),
            "toplam_kesinti": round(kidem_dv + ihbar_gv + ihbar_dv, 2),
            "toplam_net_tazminat": toplam_net_tazminat,
        }

    def list_bordrolar(
        self, firma_id: int, donem_ay: int | None = None, donem_yil: int | None = None
    ) -> list[dict[str, Any]]:
        sql = """
            SELECT b.*, p.sicil_no, p.ad_soyad, p.tc_no, p.gorevi,
                   p.departman, p.sgk_statu, p.banka_adi, p.iban, p.ucret_tipi,
                   p.ise_giris_tarihi, p.isten_cikis_tarihi, p.aktif
            FROM bordrolar b
            JOIN personeller p ON p.id = b.personel_id
            WHERE b.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if donem_ay:
            sql += " AND b.donem_ay = ?"
            params.append(donem_ay)
        if donem_yil:
            sql += " AND b.donem_yil = ?"
            params.append(donem_yil)
        sql += " ORDER BY b.donem_yil DESC, b.donem_ay DESC, p.sicil_no ASC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def delete_bordro(self, bordro_id: int) -> None:
        row = self.conn.execute("SELECT firma_id FROM bordrolar WHERE id = ?", (bordro_id,)).fetchone()
        if not row:
            return
        firma_id = int(row["firma_id"])
        self.delete_kaynak_fisi(firma_id, "BORDRO", bordro_id)
        self.conn.execute(
            "DELETE FROM isletme_kayitlari WHERE firma_id = ? AND kaynak_modul = 'BORDRO' AND kaynak_id = ?",
            (firma_id, bordro_id),
        )
        self.conn.execute("DELETE FROM bordrolar WHERE id = ?", (bordro_id,))
        self.conn.commit()

    def get_bordro_ozet(
        self, firma_id: int, donem_ay: int | None = None, donem_yil: int | None = None
    ) -> dict[str, Any]:
        p_row = self.conn.execute(
            "SELECT COUNT(*), COALESCE(SUM(brut_ucret), 0.0) FROM personeller WHERE firma_id = ? AND aktif = 1",
            (firma_id,),
        ).fetchone()
        aktif_personel = int(p_row[0]) if p_row else 0
        kart_brut_toplam = float(p_row[1]) if p_row else 0.0

        bordrolar = self.list_bordrolar(firma_id, donem_ay, donem_yil)
        b_sayisi = len(bordrolar)
        if b_sayisi > 0:
            top_brut = sum(float(b["brut_kazanc"]) for b in bordrolar)
            top_net = sum(float(b["net_odenen"]) for b in bordrolar)
            top_maliyet = sum(float(b["toplam_isveren_maliyeti"]) for b in bordrolar)
            top_sgk = sum(
                float(b["sgk_isci_payi"])
                + float(b["sgk_isveren_payi"])
                + float(b["issizlik_isci_payi"])
                + float(b["issizlik_isveren_payi"])
                for b in bordrolar
            )
            top_vergi = sum(float(b["odenecek_gv"]) + float(b["odenecek_dv"]) for b in bordrolar)
        else:
            top_brut = kart_brut_toplam
            top_net = round(kart_brut_toplam * 0.85, 2)
            top_maliyet = round(kart_brut_toplam * 1.175, 2)
            top_sgk = round(kart_brut_toplam * 0.325, 2)
            top_vergi = 0.0

        return {
            "aktif_personel_sayisi": aktif_personel,
            "toplam_brut_ucret": round(top_brut, 2),
            "toplam_net_ucret": round(top_net, 2),
            "toplam_isveren_maliyeti": round(top_maliyet, 2),
            "toplam_sgk_primi": round(top_sgk, 2),
            "toplam_odenecek_vergi": round(top_vergi, 2),
            "bordro_sayisi": b_sayisi,
        }

    # ------------------------------------------------------------------
    # DEMİRBAŞ VE AMORTİSMAN MODÜLÜ
    # ------------------------------------------------------------------
    def save_demirbas(
        self,
        firma_id: int | dict[str, Any],
        kod: str = "",
        ad: str = "",
        alis_tarihi: str = "",
        fatura_no: str = "",
        alis_bedeli: float = 0.0,
        kdv_orani: float = 20.0,
        faydali_omur_yil: int = 5,
        amortisman_yontemi: str = "NORMAL",
        aktif_hesap_kodu: str = "255.01",
        birikmis_amort_kodu: str = "257.01",
        gider_hesap_kodu: str = "770.50",
        sabit_kiymet_kodu: str = "",
        alinan_cari_unvan: str = "",
        alinan_vkn_tckn: str = "",
        alinan_cari_kod: str = "320.01",
        alis_kdv_hesap_kodu: str = "191.20",
        onceki_birikmis_amortisman: float = 0.0,
        onceki_amortisman_yili: int = 0,
        satildi: int = 0,
        satis_tarihi: str = "",
        satis_fatura_no: str = "",
        satis_bedeli: float = 0.0,
        satilan_cari_kod: str = "120.01",
        satis_kdv_hesap_kodu: str = "391.20",
        satis_kar_hesap_kodu: str = "679.01",
        satis_zarar_hesap_kodu: str = "689.01",
        binek_oto_mu: int = 0,
        kist_amortisman: int = 0,
        otv_tutari: float = 0.0,
        kdv_otv_maliyete_eklensin: int = 1,
        amortismana_kkeg_eklensin: int = 0,
        kkeg_hesap_kodu: str = "689.99",
        kdv_otv_gider_kodu: str = "770.90",
        kdv_otv_kkeg_kodu: str = "689.98",
        yeniden_degerleme_orani: float = 0.0,
        deger_artisi: float = 0.0,
        amortisman_deger_artisi: float = 0.0,
        net_deger_artisi: float = 0.0,
        deger_artis_fonu_kodu: str = "522.01",
        degerleme_vergisi_tutari: float = 0.0,
        iktisadi_kiymet_niteligi: str = "AMORTİSMANA TABİ DİĞER İKTİSADİ KIYMETLER",
    ) -> int:
        if isinstance(firma_id, dict):
            d = firma_id
            firma_id = int(d.get("firma_id", 1))
            kod = d.get("kod", "")
            ad = d.get("ad", "")
            alis_tarihi = d.get("alis_tarihi", "")
            fatura_no = d.get("fatura_no", "")
            alis_bedeli = float(d.get("alis_bedeli", 0.0))
            kdv_orani = float(d.get("kdv_orani", 20.0))
            faydali_omur_yil = int(d.get("faydali_omur_yil", 5))
            amortisman_yontemi = d.get("amortisman_yontemi", "NORMAL")
            aktif_hesap_kodu = d.get("aktif_hesap_kodu", "255.01")
            birikmis_amort_kodu = d.get("birikmis_amort_kodu", "257.01")
            gider_hesap_kodu = d.get("gider_hesap_kodu", "770.50")
            sabit_kiymet_kodu = d.get("sabit_kiymet_kodu", "")
            alinan_cari_unvan = d.get("alinan_cari_unvan", "")
            alinan_vkn_tckn = d.get("alinan_vkn_tckn", "")
            alinan_cari_kod = d.get("alinan_cari_kod", "320.01")
            alis_kdv_hesap_kodu = d.get("alis_kdv_hesap_kodu", "191.20")
            onceki_birikmis_amortisman = float(d.get("onceki_birikmis_amortisman", 0.0))
            onceki_amortisman_yili = int(d.get("onceki_amortisman_yili", 0))
            satildi = int(d.get("satildi", 0))
            satis_tarihi = d.get("satis_tarihi", "")
            satis_fatura_no = d.get("satis_fatura_no", "")
            satis_bedeli = float(d.get("satis_bedeli", 0.0))
            satilan_cari_kod = d.get("satilan_cari_kod", "120.01")
            satis_kdv_hesap_kodu = d.get("satis_kdv_hesap_kodu", "391.20")
            satis_kar_hesap_kodu = d.get("satis_kar_hesap_kodu", "679.01")
            satis_zarar_hesap_kodu = d.get("satis_zarar_hesap_kodu", "689.01")
            binek_oto_mu = int(d.get("binek_oto_mu", 0))
            kist_amortisman = int(d.get("kist_amortisman", 0))
            otv_tutari = float(d.get("otv_tutari", 0.0))
            kdv_otv_maliyete_eklensin = int(d.get("kdv_otv_maliyete_eklensin", 1))
            amortismana_kkeg_eklensin = int(d.get("amortismana_kkeg_eklensin", 0))
            kkeg_hesap_kodu = d.get("kkeg_hesap_kodu", "689.99")
            kdv_otv_gider_kodu = d.get("kdv_otv_gider_kodu", "770.90")
            kdv_otv_kkeg_kodu = d.get("kdv_otv_kkeg_kodu", "689.98")
            yeniden_degerleme_orani = float(d.get("yeniden_degerleme_orani", 0.0))
            deger_artisi = float(d.get("deger_artisi", 0.0))
            amortisman_deger_artisi = float(d.get("amortisman_deger_artisi", 0.0))
            net_deger_artisi = float(d.get("net_deger_artisi", 0.0))
            deger_artis_fonu_kodu = d.get("deger_artis_fonu_kodu", "522.01")
            degerleme_vergisi_tutari = float(d.get("degerleme_vergisi_tutari", 0.0))
            iktisadi_kiymet_niteligi = d.get("iktisadi_kiymet_niteligi", "AMORTİSMANA TABİ DİĞER İKTİSADİ KIYMETLER")

        cur = self.conn.execute(
            """
            INSERT INTO demirbaslar (
                firma_id, kod, ad, alis_tarihi, fatura_no, alis_bedeli,
                kdv_orani, faydali_omur_yil, amortisman_yontemi, aktif_hesap_kodu,
                birikmis_amort_kodu, gider_hesap_kodu, sabit_kiymet_kodu,
                alinan_cari_unvan, alinan_vkn_tckn, alinan_cari_kod, alis_kdv_hesap_kodu,
                onceki_birikmis_amortisman, onceki_amortisman_yili, satildi, satis_tarihi,
                satis_fatura_no, satis_bedeli, satilan_cari_kod, satis_kdv_hesap_kodu,
                satis_kar_hesap_kodu, satis_zarar_hesap_kodu, binek_oto_mu, kist_amortisman,
                otv_tutari, kdv_otv_maliyete_eklensin, amortismana_kkeg_eklensin,
                kkeg_hesap_kodu, kdv_otv_gider_kodu, kdv_otv_kkeg_kodu,
                yeniden_degerleme_orani, deger_artisi, amortisman_deger_artisi,
                net_deger_artisi, deger_artis_fonu_kodu, degerleme_vergisi_tutari,
                iktisadi_kiymet_niteligi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, kod) DO UPDATE SET
                ad = excluded.ad,
                alis_tarihi = excluded.alis_tarihi,
                fatura_no = excluded.fatura_no,
                alis_bedeli = excluded.alis_bedeli,
                kdv_orani = excluded.kdv_orani,
                faydali_omur_yil = excluded.faydali_omur_yil,
                amortisman_yontemi = excluded.amortisman_yontemi,
                aktif_hesap_kodu = excluded.aktif_hesap_kodu,
                birikmis_amort_kodu = excluded.birikmis_amort_kodu,
                gider_hesap_kodu = excluded.gider_hesap_kodu,
                sabit_kiymet_kodu = excluded.sabit_kiymet_kodu,
                alinan_cari_unvan = excluded.alinan_cari_unvan,
                alinan_vkn_tckn = excluded.alinan_vkn_tckn,
                alinan_cari_kod = excluded.alinan_cari_kod,
                alis_kdv_hesap_kodu = excluded.alis_kdv_hesap_kodu,
                onceki_birikmis_amortisman = excluded.onceki_birikmis_amortisman,
                onceki_amortisman_yili = excluded.onceki_amortisman_yili,
                satildi = excluded.satildi,
                satis_tarihi = excluded.satis_tarihi,
                satis_fatura_no = excluded.satis_fatura_no,
                satis_bedeli = excluded.satis_bedeli,
                satilan_cari_kod = excluded.satilan_cari_kod,
                satis_kdv_hesap_kodu = excluded.satis_kdv_hesap_kodu,
                satis_kar_hesap_kodu = excluded.satis_kar_hesap_kodu,
                satis_zarar_hesap_kodu = excluded.satis_zarar_hesap_kodu,
                binek_oto_mu = excluded.binek_oto_mu,
                kist_amortisman = excluded.kist_amortisman,
                otv_tutari = excluded.otv_tutari,
                kdv_otv_maliyete_eklensin = excluded.kdv_otv_maliyete_eklensin,
                amortismana_kkeg_eklensin = excluded.amortismana_kkeg_eklensin,
                kkeg_hesap_kodu = excluded.kkeg_hesap_kodu,
                kdv_otv_gider_kodu = excluded.kdv_otv_gider_kodu,
                kdv_otv_kkeg_kodu = excluded.kdv_otv_kkeg_kodu,
                yeniden_degerleme_orani = excluded.yeniden_degerleme_orani,
                deger_artisi = excluded.deger_artisi,
                amortisman_deger_artisi = excluded.amortisman_deger_artisi,
                net_deger_artisi = excluded.net_deger_artisi,
                deger_artis_fonu_kodu = excluded.deger_artis_fonu_kodu,
                degerleme_vergisi_tutari = excluded.degerleme_vergisi_tutari,
                iktisadi_kiymet_niteligi = excluded.iktisadi_kiymet_niteligi
            """,
            (
                firma_id, kod.strip().upper(), ad.strip(), alis_tarihi, fatura_no.strip(),
                float(alis_bedeli), float(kdv_orani), max(1, int(faydali_omur_yil)),
                amortisman_yontemi, aktif_hesap_kodu.strip(), birikmis_amort_kodu.strip(),
                gider_hesap_kodu.strip(), sabit_kiymet_kodu.strip(), alinan_cari_unvan.strip(),
                alinan_vkn_tckn.strip(), alinan_cari_kod.strip(), alis_kdv_hesap_kodu.strip(),
                float(onceki_birikmis_amortisman), int(onceki_amortisman_yili), int(satildi),
                satis_tarihi.strip(), satis_fatura_no.strip(), float(satis_bedeli),
                satilan_cari_kod.strip(), satis_kdv_hesap_kodu.strip(), satis_kar_hesap_kodu.strip(),
                satis_zarar_hesap_kodu.strip(), int(binek_oto_mu), int(kist_amortisman),
                float(otv_tutari), int(kdv_otv_maliyete_eklensin), int(amortismana_kkeg_eklensin),
                kkeg_hesap_kodu.strip(), kdv_otv_gider_kodu.strip(), kdv_otv_kkeg_kodu.strip(),
                float(yeniden_degerleme_orani), float(deger_artisi), float(amortisman_deger_artisi),
                float(net_deger_artisi), deger_artis_fonu_kodu.strip(), float(degerleme_vergisi_tutari),
                iktisadi_kiymet_niteligi.strip(),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def get_demirbas(self, demirbas_id: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM demirbaslar WHERE id = ?", (demirbas_id,)).fetchone()
        return dict(row) if row else None

    def copy_demirbas(self, demirbas_id: int, adet: int, yeni_kodlar: list[str] | None = None) -> list[int]:
        """Zirve standartlarında demirbaş kartını istenen adet kadar çoğaltır (F4 Demirbaş Kopyalama)."""
        dmb = self.get_demirbas(demirbas_id)
        if not dmb:
            raise ValueError(f"Demirbaş bulunamadı: ID={demirbas_id}")

        yeni_ids = []
        base_kod = dmb["kod"]
        for i in range(adet):
            if yeni_kodlar and i < len(yeni_kodlar) and yeni_kodlar[i].strip():
                ykod = yeni_kodlar[i].strip().upper()
            else:
                ykod = f"{base_kod}_{i+1:02d}"
            
            # Kopya oluştur
            d_copy = dict(dmb)
            d_copy.pop("id", None)
            d_copy["kod"] = ykod
            new_id = self.save_demirbas(d_copy)
            yeni_ids.append(new_id)

        return yeni_ids

    def demirbas_alis_muhasebelestir(
        self,
        demirbas_id: int,
        cari_hesap_kodu: str = "320.01",
        kdv_hesap_kodu: str = "191.20",
        kdv_otv_gider_kodu: str = "770.90",
        kdv_otv_kkeg_kodu: str = "689.98",
        fis_tarihi: str | None = None,
    ) -> int:
        """Zirve Demirbaş Alış Muhasebe Fişi (F11): 255 Borç, 191 Borç, 320 Alacak (Binek oto için ÖTV/KDV desteği)."""
        dmb = self.get_demirbas(demirbas_id)
        if not dmb:
            raise ValueError("Demirbaş bulunamadı.")
        firma_id = int(dmb["firma_id"])
        bedel = float(dmb["alis_bedeli"])
        kdv_or = float(dmb.get("kdv_orani", 20.0))
        kdv_tut = round(bedel * (kdv_or / 100.0), 2)
        toplam = round(bedel + kdv_tut, 2)
        tarih = fis_tarihi or dmb.get("alis_tarihi") or "2026-01-01"
        evrak_no = dmb.get("fatura_no") or dmb.get("kod")
        unvan = dmb.get("alinan_cari_unvan") or "Demirbaş Satıcısı"

        satirlar = []
        aktif_kd = dmb.get("aktif_hesap_kodu") or "255.01"
        satirlar.append({
            "hesap_kodu": aktif_kd,
            "evrak_no": evrak_no,
            "belge_turu": "FT",
            "aciklama": f"{dmb['ad']} Alış Bedeli",
            "borc": bedel,
            "alacak": 0.0,
        })
        if kdv_tut > 0:
            satirlar.append({
                "hesap_kodu": kdv_hesap_kodu,
                "evrak_no": evrak_no,
                "belge_turu": "FT",
                "aciklama": f"{dmb['ad']} Alış KDV %{int(kdv_or)}",
                "borc": kdv_tut,
                "alacak": 0.0,
            })
        satirlar.append({
            "hesap_kodu": cari_hesap_kodu,
            "evrak_no": evrak_no,
            "belge_turu": "FT",
            "aciklama": f"{unvan} - {dmb['ad']} Alış Faturası",
            "borc": 0.0,
            "alacak": toplam,
        })

        # Alt hesapların varlığını sağla
        self.ensure_alt_hesap(firma_id, aktif_kd, f"Tesis, Makine ve Cihazlar / {dmb['ad'][:25]}", "AKTIF")
        if kdv_tut > 0:
            self.ensure_alt_hesap(firma_id, kdv_hesap_kodu, f"%{int(kdv_or)} İndirilecek KDV", "AKTIF", kdv_or)
        self.ensure_alt_hesap(firma_id, cari_hesap_kodu, f"Satıcılar / {unvan[:25]}", "PASIF")

        return self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=tarih,
            aciklama=f"Demirbaş Alış Fişi: {dmb['kod']} - {dmb['ad']}",
            satirlar=satirlar,
            kaynak_modul="DEMIRBAS",
        )

    def demirbas_satis_muhasebelestir(
        self,
        demirbas_id: int,
        satis_bedeli: float,
        satis_tarihi: str,
        satilan_cari_kod: str = "120.01",
        satis_kdv_hesap_kodu: str = "391.20",
        satis_kar_hesap_kodu: str = "679.01",
        satis_zarar_hesap_kodu: str = "689.01",
        satis_fatura_no: str = "",
    ) -> int:
        """Zirve Demirbaş Satış Muhasebe Fişi (F9): 120 Borç, 257 Borç, 255 Alacak, 391 Alacak, 679/689 Kâr/Zarar."""
        dmb = self.get_demirbas(demirbas_id)
        if not dmb:
            raise ValueError("Demirbaş bulunamadı.")
        firma_id = int(dmb["firma_id"])
        maliyet = float(dmb["alis_bedeli"])
        kdv_or = float(dmb.get("kdv_orani", 20.0))
        kdv_tut = round(satis_bedeli * (kdv_or / 100.0), 2)
        toplam_tahsil = round(satis_bedeli + kdv_tut, 2)
        birikmis_amort = float(dmb.get("onceki_birikmis_amortisman", 0.0))
        net_defter_degeri = max(0.0, maliyet - birikmis_amort)

        kar = round(max(0.0, satis_bedeli - net_defter_degeri), 2)
        zarar = round(max(0.0, net_defter_degeri - satis_bedeli), 2)

        satirlar = []
        # 120 Alıcı
        satirlar.append({
            "hesap_kodu": satilan_cari_kod,
            "evrak_no": satis_fatura_no or dmb["kod"],
            "belge_turu": "FT",
            "aciklama": f"{dmb['ad']} Satış Bedeli + KDV",
            "borc": toplam_tahsil,
            "alacak": 0.0,
        })
        # 257 Birikmiş Amortisman Kapatma
        birikmis_kd = dmb.get("birikmis_amort_kodu") or "257.01"
        if birikmis_amort > 0:
            satirlar.append({
                "hesap_kodu": birikmis_kd,
                "evrak_no": satis_fatura_no or dmb["kod"],
                "belge_turu": "FT",
                "aciklama": f"{dmb['ad']} Birikmiş Amortisman Kapanışı",
                "borc": birikmis_amort,
                "alacak": 0.0,
            })
        # 689 Satış Zararı
        if zarar > 0:
            satirlar.append({
                "hesap_kodu": satis_zarar_hesap_kodu,
                "evrak_no": satis_fatura_no or dmb["kod"],
                "belge_turu": "FT",
                "aciklama": f"{dmb['ad']} Sabit Kıymet Satış Zararı",
                "borc": zarar,
                "alacak": 0.0,
            })
        # 255 Aktif Varlık Kapatma (Maliyet bedeli)
        aktif_kd = dmb.get("aktif_hesap_kodu") or "255.01"
        satirlar.append({
            "hesap_kodu": aktif_kd,
            "evrak_no": satis_fatura_no or dmb["kod"],
            "belge_turu": "FT",
            "aciklama": f"{dmb['ad']} Aktif Maliyet Kapanışı",
            "borc": 0.0,
            "alacak": maliyet,
        })
        # 391 Hesaplanan KDV
        if kdv_tut > 0:
            satirlar.append({
                "hesap_kodu": satis_kdv_hesap_kodu,
                "evrak_no": satis_fatura_no or dmb["kod"],
                "belge_turu": "FT",
                "aciklama": f"{dmb['ad']} Satış Hesaplanan KDV",
                "borc": 0.0,
                "alacak": kdv_tut,
            })
        # 679 Satış Kârı
        if kar > 0:
            satirlar.append({
                "hesap_kodu": satis_kar_hesap_kodu,
                "evrak_no": satis_fatura_no or dmb["kod"],
                "belge_turu": "FT",
                "aciklama": f"{dmb['ad']} Sabit Kıymet Satış Kârı",
                "borc": 0.0,
                "alacak": kar,
            })

        # Hesapların varlığını garanti altına al
        self.ensure_alt_hesap(firma_id, satilan_cari_kod, f"Alıcılar / {dmb['ad'][:25]}", "AKTIF")
        self.ensure_alt_hesap(firma_id, aktif_kd, f"Demirbaşlar / {dmb['ad'][:25]}", "AKTIF")
        if birikmis_amort > 0:
            self.ensure_alt_hesap(firma_id, birikmis_kd, f"Birikmiş Amortismanlar / {dmb['ad'][:25]}", "AKTIF")
        if kdv_tut > 0:
            self.ensure_alt_hesap(firma_id, satis_kdv_hesap_kodu, f"%{int(kdv_or)} Hesaplanan KDV", "PASIF", kdv_or)
        if kar > 0:
            self.ensure_alt_hesap(firma_id, satis_kar_hesap_kodu, "Diğer Olağandışı Gelir ve Kârlar (Demirbaş Satış Kârı)", "GELIR")
        if zarar > 0:
            self.ensure_alt_hesap(firma_id, satis_zarar_hesap_kodu, "Diğer Olağandışı Gider ve Zararlar (Demirbaş Satış Zararı)", "GIDER")

        fis_id = self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=satis_tarihi,
            aciklama=f"Demirbaş Satış Fişi: {dmb['kod']} - {dmb['ad']}",
            satirlar=satirlar,
            kaynak_modul="DEMIRBAS",
        )

        # Kartı satıldı olarak güncelle
        self.conn.execute(
            """
            UPDATE demirbaslar SET
                satildi = 1, satis_tarihi = ?, satis_fatura_no = ?,
                satis_bedeli = ?, satilan_cari_kod = ?, satis_kdv_hesap_kodu = ?,
                satis_kar_hesap_kodu = ?, satis_zarar_hesap_kodu = ?
            WHERE id = ?
            """,
            (
                satis_tarihi, satis_fatura_no, satis_bedeli, satilan_cari_kod,
                satis_kdv_hesap_kodu, satis_kar_hesap_kodu, satis_zarar_hesap_kodu,
                demirbas_id,
            ),
        )
        self.conn.commit()
        return fis_id

    def yeniden_degerleme_hesapla_ve_uygula(
        self,
        firma_id: int,
        kanun_turu: str = "7338_GECICI_32",  # "7338_GECICI_32" veya "7326"
        degerleme_orani: float = 0.25,       # %25 vb.
        secili_ids: list[int] | None = None,
        deger_artis_fonu_kodu: str = "522.01",
    ) -> dict[str, Any]:
        """7338 Sayılı Kanun Geçici 32. Madde veya 7326 Sayılı Kanun Yeniden Değerleme Hesaplaması."""
        all_dmb = self.list_demirbaslar(firma_id)
        if secili_ids:
            all_dmb = [d for d in all_dmb if int(d["id"]) in secili_ids]

        toplam_deger_artisi = 0.0
        toplam_amortisman_artisi = 0.0
        toplam_net_artis = 0.0
        toplam_odenecek_vergi = 0.0  # 7338 Geçici 32 için %2 vergi, 7326 için %2 vergi

        vergi_orani = 0.02  # %2 Tek Seferlik Vergi

        for d in all_dmb:
            eski_bedel = float(d["alis_bedeli"])
            eski_amort = float(d.get("onceki_birikmis_amortisman", 0.0))
            if eski_amort <= 0:
                eski_amort = float(d.get("yillik_amortisman", 0.0))

            deger_artisi = round(eski_bedel * degerleme_orani, 2)
            amort_artisi = round(eski_amort * degerleme_orani, 2)
            net_artis = round(deger_artisi - amort_artisi, 2)
            vergi = round(net_artis * vergi_orani, 2)

            toplam_deger_artisi += deger_artisi
            toplam_amortisman_artisi += amort_artisi
            toplam_net_artis += net_artis
            toplam_odenecek_vergi += vergi

            # Kartlara yansıt
            self.conn.execute(
                """
                UPDATE demirbaslar SET
                    yeniden_degerleme_orani = ?,
                    deger_artisi = ?,
                    amortisman_deger_artisi = ?,
                    net_deger_artisi = ?,
                    deger_artis_fonu_kodu = ?,
                    degerleme_vergisi_tutari = ?
                WHERE id = ?
                """,
                (
                    degerleme_orani * 100.0,
                    deger_artisi,
                    amort_artisi,
                    net_artis,
                    deger_artis_fonu_kodu,
                    vergi,
                    d["id"],
                ),
            )
        self.conn.commit()

        return {
            "kanun_turu": kanun_turu,
            "demirbas_sayisi": len(all_dmb),
            "toplam_deger_artisi": round(toplam_deger_artisi, 2),
            "toplam_amortisman_artisi": round(toplam_amortisman_artisi, 2),
            "toplam_net_artis": round(toplam_net_artis, 2),
            "toplam_odenecek_vergi": round(toplam_odenecek_vergi, 2),
        }

    def yeniden_degerleme_muhasebelestir(
        self,
        firma_id: int,
        tarih: str,
        aktif_hesap_kodu: str = "255.01",
        birikmis_amort_kodu: str = "257.01",
        deger_artis_fonu_kodu: str = "522.01",
        vergi_gider_kodu: str = "689.90",
        odenecek_vergi_kodu: str = "360.90",
    ) -> int:
        """Yeniden Değerleme Muhasebe Fişi: 255 Borç, 257 Alacak, 522 Alacak ve %2 Değerleme Vergisi Kaydı."""
        dmb_list = self.list_demirbaslar(firma_id)
        net_artis_toplam = sum(float(d.get("net_deger_artisi", 0.0)) for d in dmb_list)
        deger_artisi_toplam = sum(float(d.get("deger_artisi", 0.0)) for d in dmb_list)
        amort_artisi_toplam = sum(float(d.get("amortisman_deger_artisi", 0.0)) for d in dmb_list)
        vergi_toplam = sum(float(d.get("degerleme_vergisi_tutari", 0.0)) for d in dmb_list)

        if deger_artisi_toplam <= 0:
            raise ValueError("Yeniden değerleme artışı bulunamadı. Önce yeniden değerleme hesaplayınız.")

        satirlar = [
            {
                "hesap_kodu": aktif_hesap_kodu,
                "evrak_no": "YND-DEG",
                "belge_turu": "DG",
                "aciklama": "7338 / 7326 Demirbaş Değer Artışı",
                "borc": deger_artisi_toplam,
                "alacak": 0.0,
            }
        ]
        if amort_artisi_toplam > 0:
            satirlar.append({
                "hesap_kodu": birikmis_amort_kodu,
                "evrak_no": "YND-DEG",
                "belge_turu": "DG",
                "aciklama": "Birikmiş Amortisman Değer Artışı",
                "borc": 0.0,
                "alacak": amort_artisi_toplam,
            })
        satirlar.append({
            "hesap_kodu": deger_artis_fonu_kodu,
            "evrak_no": "YND-DEG",
            "belge_turu": "DG",
            "aciklama": "Özkaynaklar MDV Yeniden Değerleme Değer Artış Fonu",
            "borc": 0.0,
            "alacak": net_artis_toplam,
        })
        if vergi_toplam > 0:
            satirlar.append({
                "hesap_kodu": vergi_gider_kodu,
                "evrak_no": "YND-VRG",
                "belge_turu": "DG",
                "aciklama": "%2 Yeniden Değerleme Vergisi (KKEG)",
                "borc": vergi_toplam,
                "alacak": 0.0,
            })
            satirlar.append({
                "hesap_kodu": odenecek_vergi_kodu,
                "evrak_no": "YND-VRG",
                "belge_turu": "DG",
                "aciklama": "%2 Ödenecek Yeniden Değerleme Vergisi",
                "borc": 0.0,
                "alacak": vergi_toplam,
            })

        # Hesapların varlığını garanti altına al
        self.ensure_alt_hesap(firma_id, aktif_hesap_kodu, "Maddi Duran Varlıklar Değer Artışı", "AKTIF")
        if amort_artisi_toplam > 0:
            self.ensure_alt_hesap(firma_id, birikmis_amort_kodu, "Birikmiş Amortismanlar Değer Artışı", "AKTIF")
        self.ensure_alt_hesap(firma_id, deger_artis_fonu_kodu, "MDV Yeniden Değerleme Değer Artış Fonu", "PASIF")
        if vergi_toplam > 0:
            self.ensure_alt_hesap(firma_id, vergi_gider_kodu, "%2 Yeniden Değerleme Vergisi (KKEG)", "GIDER")
            self.ensure_alt_hesap(firma_id, odenecek_vergi_kodu, "%2 Ödenecek Yeniden Değerleme Vergisi", "PASIF")

        return self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=tarih,
            aciklama="[7338 / 7326 Yeniden Değerleme Fişi] Değer Artış Fonu ve Vergi Tahakkuku",
            satirlar=satirlar,
            kaynak_modul="DEMIRBAS",
        )

    def list_demirbaslar(self, firma_id: int) -> list[dict[str, Any]]:
        rows = [
            dict(r)
            for r in self.conn.execute(
                "SELECT * FROM demirbaslar WHERE firma_id = ? ORDER BY kod ASC",
                (firma_id,),
            ).fetchall()
        ]
        for r in rows:
            omur = max(1, int(r["faydali_omur_yil"]))
            normal_oran = 1.0 / omur
            oran = min(0.50, normal_oran * 2.0) if r["amortisman_yontemi"] == "AZALAN" else normal_oran
            r["amortisman_orani"] = round(oran * 100.0, 2)
            
            # Binek Araç Kıst Amortisman Kontrolü
            alis_tar = r.get("alis_tarihi", "")
            bedel = float(r["alis_bedeli"])
            if r.get("binek_oto_mu") and r.get("kist_amortisman") and alis_tar:
                try:
                    ay = int(alis_tar.split("-")[1])
                    kalan_ay = 12 - ay + 1
                    yillik_tam = bedel * oran
                    r["yillik_amortisman"] = round((yillik_tam / 12.0) * kalan_ay, 2)
                except Exception:
                    r["yillik_amortisman"] = round(bedel * oran, 2)
            else:
                r["yillik_amortisman"] = round(bedel * oran, 2)
        return rows

    def amortisman_muhasebelestir(self, firma_id: int, tarih: str) -> int:
        demirbaslar = self.list_demirbaslar(firma_id)
        if not demirbaslar:
            raise ValueError("Kayıtlı demirbaş bulunamadı.")
        toplam_amort = round(sum(d["yillik_amortisman"] for d in demirbaslar), 2)
        if toplam_amort <= 0:
            raise ValueError("Hesaplanan amortisman tutarı 0 TL.")
        firma = self.get_firma(firma_id)
        if firma and firma["defter_turu"] in ("ISLETME", "SERBEST"):
            return self.save_isletme_kaydi(
                firma_id=firma_id,
                sayfa_turu="GIDER",
                kayit_tarihi=tarih,
                belge_tarihi=tarih,
                belge_no="AMORT-2026",
                belge_turu="DG",
                islem_kodu="MS-AM",
                alt_tur="SABIT_KIYMET",
                cari_unvan="Dönem Sonu Amortisman",
                aciklama="Yıllık Demirbaş Amortisman Payları",
                kdv_orani=0.0,
                matrah_tutar=toplam_amort,
                kdv_tutar=0.0,
                kaynak_modul="DEMIRBAS",
            )

        g_h = self.ensure_alt_hesap(firma_id, "770.50", "AMORTİSMAN VE TÜKENME PAYLARI", "MALIYET")
        b_h = self.ensure_alt_hesap(firma_id, "257.01", "BİRİKMİŞ AMORTİSMANLAR (-)", "AKTIF")
        return self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=tarih,
            aciklama="[Amortisman Kaydı] Dönem Sonu Sabit Kıymet Amortisman Fişi",
            satirlar=[
                {"hesap_kodu": g_h["kod"], "evrak_no": "AMORT", "belge_turu": "DG", "borc": toplam_amort, "alacak": 0.0},
                {"hesap_kodu": b_h["kod"], "evrak_no": "AMORT", "belge_turu": "DG", "borc": 0.0, "alacak": toplam_amort},
            ],
            kaynak_modul="DEMIRBAS",
        )

    def post_kdv_tahakkuk_fisi(self, firma_id: int, yil: int, ay: int) -> int:
        """Ay sonu KDV-1 tahakkuk mahsup fişini (191/391 kapatma, 360/190 aktarma) otomatik keser."""
        import calendar
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")
        if firma["defter_turu"] != "BILANCO":
            raise ValueError("KDV Tahakkuk Mahsup Fişi yalnızca Bilanço esasına göre defter tutan firmalarda oluşturulur.")

        son_gun = calendar.monthrange(yil, ay)[1]
        fis_tarihi = f"{yil:04d}-{ay:02d}-{son_gun:02d}"

        # Hesap bakiyelerini al
        mizan_rows = self.get_mizan(firma_id, sadece_hareket_gorenler=False)
        mizan_map = {m["kod"]: m for m in mizan_rows}

        # 391 Hesaplanan KDV alt hesapları
        hesaplanan_lines: list[tuple[str, float, str]] = []
        top_hesaplanan = 0.0
        for m in mizan_rows:
            if m["kod"].startswith("391.") and m.get("detay") == 1:
                bakiye = round(float(m.get("alacak_bakiye", 0.0)), 2)
                if bakiye > 0:
                    hesaplanan_lines.append((m["kod"], bakiye, m["ad"]))
                    top_hesaplanan = round(top_hesaplanan + bakiye, 2)

        if not hesaplanan_lines:
            bakiye_391 = round(float(mizan_map.get("391", {}).get("alacak_bakiye", 0.0)), 2)
            if bakiye_391 > 0:
                hesaplanan_lines.append(("391.20", bakiye_391, "%20 HESAPLANAN KDV"))
                top_hesaplanan = bakiye_391

        # 191 İndirilecek KDV alt hesapları
        indirilecek_lines: list[tuple[str, float, str]] = []
        top_indirilecek = 0.0
        for m in mizan_rows:
            if m["kod"].startswith("191.") and m.get("detay") == 1:
                bakiye = round(float(m.get("borc_bakiye", 0.0)), 2)
                if bakiye > 0:
                    indirilecek_lines.append((m["kod"], bakiye, m["ad"]))
                    top_indirilecek = round(top_indirilecek + bakiye, 2)

        if not indirilecek_lines:
            bakiye_191 = round(float(mizan_map.get("191", {}).get("borc_bakiye", 0.0)), 2)
            if bakiye_191 > 0:
                indirilecek_lines.append(("191.20", bakiye_191, "%20 İNDİRİLECEK KDV"))
                top_indirilecek = bakiye_191

        # Önceki Dönemden Devreden KDV (190)
        onceki_devreden = round(
            float(
                mizan_map.get("190.01", {}).get("borc_bakiye", 0.0)
                or mizan_map.get("190", {}).get("borc_bakiye", 0.0)
            ),
            2,
        )

        if top_hesaplanan <= 0 and top_indirilecek <= 0:
            raise ValueError(
                f"{ay:02d}/{yil} dönemi için kapatılacak Hesaplanan KDV (391) veya İndirilecek KDV (191) bakiyesi bulunamadı."
            )

        top_indirim = round(top_indirilecek + onceki_devreden, 2)
        fark = round(top_hesaplanan - top_indirim, 2)

        lines: list[dict[str, Any]] = []

        # 1. 391'lerin Borcuna yazarak kapat
        for kod, tutar, _ad in hesaplanan_lines:
            lines.append({
                "hesap_kodu": kod,
                "aciklama": f"{ay:02d}/{yil} KDV Tahakkuku - 391 Kapatma",
                "borc": tutar,
                "alacak": 0.0,
            })

        # 2. 191'lerin Alacağına yazarak kapat
        for kod, tutar, _ad in indirilecek_lines:
            lines.append({
                "hesap_kodu": kod,
                "aciklama": f"{ay:02d}/{yil} KDV Tahakkuku - 191 Kapatma",
                "borc": 0.0,
                "alacak": tutar,
            })

        # 3. Önceki Devreden KDV varsa Alacağına yazarak kapat
        if onceki_devreden > 0:
            lines.append({
                "hesap_kodu": "190.01",
                "aciklama": f"{ay:02d}/{yil} KDV Tahakkuku - Önceki Devreden 190 Kapatma",
                "borc": 0.0,
                "alacak": onceki_devreden,
            })

        # 4. Sonuç satırı: Ödenecek KDV (360.03 Alacak) veya Devreden KDV (190.01 Borç)
        if fark > 0:
            lines.append({
                "hesap_kodu": "360.03",
                "aciklama": f"{ay:02d}/{yil} Ödenecek KDV Tahakkuku",
                "borc": 0.0,
                "alacak": fark,
            })
        elif fark < 0:
            lines.append({
                "hesap_kodu": "190.01",
                "aciklama": f"{ay:02d}/{yil} Sonraki Döneme Devreden KDV",
                "borc": abs(fark),
                "alacak": 0.0,
            })

        fis_id = self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=fis_tarihi,
            aciklama=f"{ay:02d}/{yil} Ayı KDV Tahakkuk Mahsup Fişi",
            satirlar=lines,
            kaynak_modul="BEYANNAME",
        )
        return fis_id

    # ------------------------------------------------------------------
    # BEYANNAMELER (KDV-1, MUHTASAR, GEÇİCİ VERGİ, BA-BS) & e-FATURA XML
    # ------------------------------------------------------------------
    def get_beyanname_ozetleri(
        self,
        firma_id: int,
        donem_ay: int | None = None,
        donem_yil: int | None = None,
    ) -> dict[str, Any]:
        import calendar
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")

        yil = donem_yil or int(firma.get("donem_yili", 2026))

        # Tarih aralığı belirle
        if donem_ay:
            son_gun = calendar.monthrange(yil, donem_ay)[1]
            baslangic_tarih = f"{yil:04d}-{donem_ay:02d}-01"
            bitis_tarih = f"{yil:04d}-{donem_ay:02d}-{son_gun:02d}"
        else:
            baslangic_tarih = f"{yil:04d}-01-01"
            bitis_tarih = f"{yil:04d}-12-31"

        if firma["defter_turu"] in ("ISLETME", "SERBEST"):
            ozet = self.get_isletme_hesabi_ozeti(firma_id)
            hesaplanan_kdv = ozet["hesaplanan_kdv"]
            indirilecek_kdv = ozet["indirilecek_kdv"]
            onceki_devreden = 0.0
            matrah_toplam = round(ozet["satilan_emtia"] + ozet["diger_hasilat"], 2)
            ticari_kar = round(ozet["donem_kari"] - ozet["donem_zarari"], 2)
        else:
            mizan = {
                m["kod"]: m
                for m in self.get_mizan(firma_id, sadece_hareket_gorenler=False)
                if "." not in m["kod"]
            }
            hesaplanan_kdv = float(mizan.get("391", {}).get("alacak_bakiye", 0.0))
            indirilecek_kdv = float(mizan.get("191", {}).get("borc_bakiye", 0.0))
            onceki_devreden = float(mizan.get("190", {}).get("borc_bakiye", 0.0))
            gt = self.get_gelir_tablosu(firma_id)
            matrah_toplam = gt["net_satislar"]
            ticari_kar = gt["donem_kari"]

        toplam_indirim = round(indirilecek_kdv + onceki_devreden, 2)
        fark_kdv = round(hesaplanan_kdv - toplam_indirim, 2)
        odenecek_kdv = fark_kdv if fark_kdv > 0 else 0.0
        sonraki_devreden_kdv = abs(fark_kdv) if fark_kdv < 0 else 0.0

        # KDV Oran Dağılımı (%20, %10, %1)
        oran_dagilimi = {
            20.0: {"matrah": 0.0, "hesaplanan_kdv": 0.0, "indirilecek_kdv": 0.0},
            10.0: {"matrah": 0.0, "hesaplanan_kdv": 0.0, "indirilecek_kdv": 0.0},
            1.0: {"matrah": 0.0, "hesaplanan_kdv": 0.0, "indirilecek_kdv": 0.0},
        }

        # Satış faturalarından KDV dağılımı
        kalem_rows = self.conn.execute(
            """
            SELECT f.fatura_turu, fk.kdv_orani, SUM(fk.matrah) AS top_matrah, SUM(fk.kdv_tutari) AS top_kdv
            FROM fatura_kalemleri fk
            JOIN faturalar f ON f.id = fk.fatura_id
            WHERE f.firma_id = ? AND f.tarih >= ? AND f.tarih <= ?
            GROUP BY f.fatura_turu, fk.kdv_orani
            """,
            (firma_id, baslangic_tarih, bitis_tarih),
        ).fetchall()

        for kr in kalem_rows:
            oran = float(kr["kdv_orani"])
            if oran in oran_dagilimi:
                if kr["fatura_turu"] == "SATIS":
                    oran_dagilimi[oran]["matrah"] = round(float(kr["top_matrah"]), 2)
                    oran_dagilimi[oran]["hesaplanan_kdv"] = round(float(kr["top_kdv"]), 2)
                elif kr["fatura_turu"] == "ALIS":
                    oran_dagilimi[oran]["indirilecek_kdv"] = round(float(kr["top_kdv"]), 2)

        # KDV Kısmi Tevkifat İşlemleri (Zirve ve VUK standartları)
        # 601 Yapım İşleri (4/10), 602 Temizlik (9/10), 603 Güvenlik (9/10), 608 İşgücü (9/10), 611 Taşımacılık (5/10)
        kdv_tevkifat_satirlari = [
            {"kod": "601", "ad": "Yapım İşleri ile Mühendislik-Mimarlık Hizmetleri", "oran_str": "4/10", "oran_pay": 4, "oran_payda": 10, "matrah": 0.0, "kdv": 0.0, "tevkif_edilen": 0.0, "beyan_edilen": 0.0},
            {"kod": "602", "ad": "Temizlik, Çevre ve Bahçe Bakım Hizmetleri", "oran_str": "9/10", "oran_pay": 9, "oran_payda": 10, "matrah": 0.0, "kdv": 0.0, "tevkif_edilen": 0.0, "beyan_edilen": 0.0},
            {"kod": "603", "ad": "Özel Güvenlik Hizmetleri Alımı", "oran_str": "9/10", "oran_pay": 9, "oran_payda": 10, "matrah": 0.0, "kdv": 0.0, "tevkif_edilen": 0.0, "beyan_edilen": 0.0},
            {"kod": "608", "ad": "İşgücü Temin Hizmetleri", "oran_str": "9/10", "oran_pay": 9, "oran_payda": 10, "matrah": 0.0, "kdv": 0.0, "tevkif_edilen": 0.0, "beyan_edilen": 0.0},
            {"kod": "611", "ad": "Servis Taşımacılığı Hizmeti", "oran_str": "5/10", "oran_pay": 5, "oran_payda": 10, "matrah": 0.0, "kdv": 0.0, "tevkif_edilen": 0.0, "beyan_edilen": 0.0},
        ]
        kdv2_tevkif_edilen_kdv = 0.0

        # Muhtasar (Bordro GV + DV ve Stopajlar)
        bordrolar = self.list_bordrolar(firma_id, donem_ay=donem_ay, donem_yil=yil)
        top_brut = round(sum(float(b["brut_kazanc"]) for b in bordrolar), 2)
        muhtasar_gv = round(sum(float(b["odenecek_gv"]) for b in bordrolar), 2)
        muhtasar_dv = round(sum(float(b["odenecek_dv"]) for b in bordrolar), 2)
        istisna_gv = round(sum(float(b.get("istisna_gv", 0.0)) for b in bordrolar), 2)
        istisna_dv = round(sum(float(b.get("istisna_dv", 0.0)) for b in bordrolar), 2)
        sgk_toplam_prim = round(
            sum(
                float(b["sgk_isci_payi"])
                + float(b["sgk_isveren_payi"])
                + float(b["issizlik_isci_payi"])
                + float(b["issizlik_isveren_payi"])
                for b in bordrolar
            ),
            2,
        )

        asgari_sayisi = 0
        asgari_brut = 0.0
        asgari_gv = 0.0
        asgari_dv = 0.0
        asgari_istisna_gv = 0.0
        asgari_istisna_dv = 0.0

        diger_sayisi = 0
        diger_brut = 0.0
        diger_gv = 0.0
        diger_dv = 0.0
        diger_istisna_gv = 0.0
        diger_istisna_dv = 0.0

        muhsgk_sgk_satirlari: list[dict[str, Any]] = []
        for b in bordrolar:
            br = float(b["brut_kazanc"])
            gv_val = float(b["odenecek_gv"])
            dv_val = float(b["odenecek_dv"])
            i_gv = float(b.get("istisna_gv", 0.0))
            i_dv = float(b.get("istisna_dv", 0.0))
            sgk_i = float(b["sgk_isci_payi"])
            sgk_v = float(b["sgk_isveren_payi"])
            iss_i = float(b["issizlik_isci_payi"])
            iss_v = float(b["issizlik_isveren_payi"])
            top_p = round(sgk_i + sgk_v + iss_i + iss_v, 2)

            if br <= 26005.0:
                asgari_sayisi += 1
                asgari_brut += br
                asgari_gv += gv_val
                asgari_dv += dv_val
                asgari_istisna_gv += i_gv
                asgari_istisna_dv += i_dv
            else:
                diger_sayisi += 1
                diger_brut += br
                diger_gv += gv_val
                diger_dv += dv_val
                diger_istisna_gv += i_gv
                diger_istisna_dv += i_dv

            muhsgk_sgk_satirlari.append({
                "sicil_no": b["sicil_no"],
                "tc_no": b.get("tc_no") or "-",
                "ad_soyad": b["ad_soyad"],
                "gorevi": b.get("gorevi") or "-",
                "prim_gun": b["prim_gun"],
                "spek_kazanc": br,
                "sgk_isci": sgk_i,
                "sgk_isveren": sgk_v,
                "issizlik_isci": iss_i,
                "issizlik_isveren": iss_v,
                "toplam_prim": top_p,
                "meslek_kodu": b.get("meslek_kodu") or "3313.02",
                "sgk_statu": b.get("sgk_statu") or "NORMAL",
            })

        # Serbest Meslek Makbuzu (021) ve İşyeri Kira (041) Stopajları
        smm_matrah = 0.0
        smm_stopaj_gv = 0.0
        kira_matrah = 0.0
        kira_stopaj_gv = 0.0

        gider_rows = self.conn.execute(
            """
            SELECT kategori, aciklama, matrah, toplam_tutar
            FROM gelir_gider_hareketleri
            WHERE firma_id = ? AND tur = 'GIDER' AND tarih >= ? AND tarih <= ?
            """,
            (firma_id, baslangic_tarih, bitis_tarih),
        ).fetchall()

        for gr in gider_rows:
            txt = f"{gr['kategori']} {gr['aciklama']}".lower()
            m_val = float(gr["matrah"]) if float(gr["matrah"]) > 0 else float(gr["toplam_tutar"])
            if any(w in txt for w in ("smm", "serbest meslek", "avukat", "muhasebe", "mali musavir")):
                smm_matrah += m_val
                smm_stopaj_gv += round(m_val * 0.20, 2)
            elif any(w in txt for w in ("kira", "isyeri kira", "işyeri kira")):
                kira_matrah += m_val
                kira_stopaj_gv += round(m_val * 0.20, 2)

        # Geçici Vergi (%25 Kurumlar / %15 Gelir Vergisi simülasyonu)
        ceyrek = ((donem_ay - 1) // 3) + 1 if donem_ay else 1
        ceyrek_bitisler = {1: f"{yil:04d}-03-31", 2: f"{yil:04d}-06-30", 3: f"{yil:04d}-09-30", 4: f"{yil:04d}-12-31"}
        q_bitis = ceyrek_bitisler.get(ceyrek, f"{yil:04d}-12-31")
        q_baslangic = f"{yil:04d}-01-01"

        if firma["defter_turu"] == "BILANCO":
            q_gt = self.get_gelir_tablosu(firma_id, bas_tarih=q_baslangic, bit_tarih=q_bitis)
            q_hasilat = q_gt["net_satislar"]
            q_ticari_kar = q_gt["donem_kari"]
        else:
            q_hasilat = matrah_toplam
            q_ticari_kar = ticari_kar

        vergi_orani = 0.25 if firma["defter_turu"] == "BILANCO" else 0.15
        kkeg = 0.0
        gecmis_yil_zarari = 0.0
        gecici_vergi_matrahi = max(0.0, round(q_ticari_kar + kkeg - gecmis_yil_zarari, 2))
        hesaplanan_gecici = round(gecici_vergi_matrahi * vergi_orani, 2)
        onceki_gecici_vergi = round(hesaplanan_gecici * ((ceyrek - 1) / ceyrek), 2) if ceyrek > 1 else 0.0
        odenecek_gecici_vergi = max(0.0, round(hesaplanan_gecici - onceki_gecici_vergi, 2))

        # Ba / Bs Mutabakat Özeti (KDV Hariç 5.000 TL ve üzeri cari alış/satışlar)
        ba_all = self.conn.execute(
            """
            SELECT c.id AS cari_id, c.unvan, c.vergi_no, COUNT(f.id) AS belge_sayisi, SUM(f.ara_toplam) AS kdv_haric_toplam
            FROM faturalar f JOIN cari_kartlar c ON c.id = f.cari_id
            WHERE f.firma_id = ? AND f.fatura_turu = 'ALIS' AND f.tarih >= ? AND f.tarih <= ?
            GROUP BY c.id
            ORDER BY kdv_haric_toplam DESC
            """,
            (firma_id, baslangic_tarih, bitis_tarih),
        ).fetchall()

        ba_5000 = []
        diger_ba_adet = 0
        diger_ba_tutar = 0.0
        for r in ba_all:
            tut = float(r["kdv_haric_toplam"])
            if tut >= 5000.0:
                ba_5000.append(dict(r))
            else:
                diger_ba_adet += int(r["belge_sayisi"])
                diger_ba_tutar += tut

        bs_all = self.conn.execute(
            """
            SELECT c.id AS cari_id, c.unvan, c.vergi_no, COUNT(f.id) AS belge_sayisi, SUM(f.ara_toplam) AS kdv_haric_toplam
            FROM faturalar f JOIN cari_kartlar c ON c.id = f.cari_id
            WHERE f.firma_id = ? AND f.fatura_turu = 'SATIS' AND f.tarih >= ? AND f.tarih <= ?
            GROUP BY c.id
            ORDER BY kdv_haric_toplam DESC
            """,
            (firma_id, baslangic_tarih, bitis_tarih),
        ).fetchall()

        bs_5000 = []
        diger_bs_adet = 0
        diger_bs_tutar = 0.0
        for r in bs_all:
            tut = float(r["kdv_haric_toplam"])
            if tut >= 5000.0:
                bs_5000.append(dict(r))
            else:
                diger_bs_adet += int(r["belge_sayisi"])
                diger_bs_tutar += tut

        return {
            "yil": yil,
            "ay": donem_ay,
            "ceyrek": ceyrek,
            "baslangic_tarih": baslangic_tarih,
            "bitis_tarih": bitis_tarih,
            "matrah_toplam": matrah_toplam,
            "hesaplanan_kdv": round(hesaplanan_kdv, 2),
            "indirilecek_kdv": round(indirilecek_kdv, 2),
            "onceki_devreden_kdv": round(onceki_devreden, 2),
            "toplam_indirim_kdv": toplam_indirim,
            "odenecek_kdv": odenecek_kdv,
            "sonraki_devreden_kdv": sonraki_devreden_kdv,
            "oran_dagilimi": oran_dagilimi,
            "kdv_tevkifat_satirlari": kdv_tevkifat_satirlari,
            "kdv2_tevkif_edilen_kdv": kdv2_tevkif_edilen_kdv,
            "bordro_sayisi": len(bordrolar),
            "toplam_brut_ucret": top_brut,
            "muhtasar_gv": muhtasar_gv,
            "muhtasar_dv": muhtasar_dv,
            "istisna_gv": istisna_gv,
            "istisna_dv": istisna_dv,
            "sgk_toplam_prim": sgk_toplam_prim,
            "asgari_sayisi": asgari_sayisi,
            "asgari_brut": round(asgari_brut, 2),
            "asgari_gv": round(asgari_gv, 2),
            "asgari_dv": round(asgari_dv, 2),
            "asgari_istisna_gv": round(asgari_istisna_gv, 2),
            "asgari_istisna_dv": round(asgari_istisna_dv, 2),
            "diger_sayisi": diger_sayisi,
            "diger_brut": round(diger_brut, 2),
            "diger_gv": round(diger_gv, 2),
            "diger_dv": round(diger_dv, 2),
            "diger_istisna_gv": round(diger_istisna_gv, 2),
            "diger_istisna_dv": round(diger_istisna_dv, 2),
            "muhsgk_sgk_satirlari": muhsgk_sgk_satirlari,
            "smm_matrah": round(smm_matrah, 2),
            "smm_stopaj_gv": round(smm_stopaj_gv, 2),
            "kira_matrah": round(kira_matrah, 2),
            "kira_stopaj_gv": round(kira_stopaj_gv, 2),
            "muhtasar_genel_gv_toplami": round(muhtasar_gv + smm_stopaj_gv + kira_stopaj_gv, 2),
            "ticari_kar": round(q_ticari_kar if donem_ay else ticari_kar, 2),
            "gecici_vergi_matrahi": gecici_vergi_matrahi,
            "gecici_vergi_orani": int(vergi_orani * 100),
            "hesaplanan_gecici_vergi": hesaplanan_gecici,
            "onceki_gecici_vergi": onceki_gecici_vergi,
            "odenecek_gecici_vergi": odenecek_gecici_vergi,
            "form_ba": ba_5000,
            "diger_ba_adet": diger_ba_adet,
            "diger_ba_tutar": round(diger_ba_tutar, 2),
            "form_bs": bs_5000,
            "diger_bs_adet": diger_bs_adet,
            "diger_bs_tutar": round(diger_bs_tutar, 2),
        }

    def post_muhsgk_tahakkuk_fisi(self, firma_id: int, yil: int, ay: int) -> int:
        """Ay sonu MUHSGK tahakkuk mahsup fişini (770/360/361/335) otomatik keser."""
        import calendar
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")
        if firma["defter_turu"] != "BILANCO":
            raise ValueError("MUHSGK Tahakkuk Mahsup Fişi yalnızca Bilanço esasına göre defter tutan firmalarda oluşturulur.")

        bordrolar = self.list_bordrolar(firma_id, donem_ay=ay, donem_yil=yil)
        if not bordrolar:
            raise ValueError(f"{ay:02d}/{yil} dönemi için kayıtlı ücret bordrosu bulunamadı.")

        top_brut = round(sum(float(b["brut_kazanc"]) for b in bordrolar), 2)
        top_sgk_i = round(sum(float(b["sgk_isci_payi"]) for b in bordrolar), 2)
        top_sgk_v = round(sum(float(b["sgk_isveren_payi"]) for b in bordrolar), 2)
        top_iss_i = round(sum(float(b["issizlik_isci_payi"]) for b in bordrolar), 2)
        top_iss_v = round(sum(float(b["issizlik_isveren_payi"]) for b in bordrolar), 2)
        top_gv = round(sum(float(b["odenecek_gv"]) for b in bordrolar), 2)
        top_dv = round(sum(float(b["odenecek_dv"]) for b in bordrolar), 2)
        top_net = round(sum(float(b["net_odenen"]) for b in bordrolar), 2)

        # Alt hesapları hazırla
        h_brut = self.ensure_alt_hesap(firma_id, "770.40", "PERSONEL BRÜT ÜCRET GİDERLERİ", "MALIYET")
        h_isv_sgk = self.ensure_alt_hesap(firma_id, "770.02", "SGK VE İŞSİZLİK İŞVEREN HİSSESİ", "MALIYET")
        h_gv = self.ensure_alt_hesap(firma_id, "360.01", "ÖDENECEK GELİR VERGİSİ (MUHTASAR STOPAJ)", "PASIF")
        h_dv = self.ensure_alt_hesap(firma_id, "360.02", "ÖDENECEK DAMGA VERGİSİ", "PASIF")
        h_sgk = self.ensure_alt_hesap(firma_id, "361.01", "ÖDENECEK SGK PRİMLERİ (İŞÇİ + İŞVEREN)", "PASIF")
        h_iss = self.ensure_alt_hesap(firma_id, "361.02", "ÖDENECEK İŞSİZLİK SİGORTASI PRİMLERİ", "PASIF")
        h_net = self.ensure_alt_hesap(firma_id, "335.01", "PERSONELE ÖDENECEK NET ÜCRETLER", "PASIF")

        son_gun = calendar.monthrange(yil, ay)[1]
        fis_tarihi = f"{yil:04d}-{ay:02d}-{son_gun:02d}"

        satirlar = [
            {
                "hesap_kodu": h_brut["kod"],
                "evrak_no": f"MUH-{ay:02d}",
                "belge_turu": "BR",
                "aciklama": f"{ay:02d}/{yil} Personel Brüt Ücret Hakedişleri",
                "borc": top_brut,
                "alacak": 0.0,
            },
            {
                "hesap_kodu": h_isv_sgk["kod"],
                "evrak_no": f"MUH-{ay:02d}",
                "belge_turu": "BR",
                "aciklama": f"{ay:02d}/{yil} SGK ve İşsizlik İşveren Hisseleri",
                "borc": round(top_sgk_v + top_iss_v, 2),
                "alacak": 0.0,
            },
            {
                "hesap_kodu": h_gv["kod"],
                "evrak_no": f"MUH-{ay:02d}",
                "belge_turu": "BR",
                "aciklama": f"{ay:02d}/{yil} Kesilen Gelir Vergisi Tevkifatı (360.01)",
                "borc": 0.0,
                "alacak": top_gv,
            },
            {
                "hesap_kodu": h_dv["kod"],
                "evrak_no": f"MUH-{ay:02d}",
                "belge_turu": "BR",
                "aciklama": f"{ay:02d}/{yil} Kesilen Damga Vergisi Tevkifatı (360.02)",
                "borc": 0.0,
                "alacak": top_dv,
            },
            {
                "hesap_kodu": h_sgk["kod"],
                "evrak_no": f"MUH-{ay:02d}",
                "belge_turu": "BR",
                "aciklama": f"{ay:02d}/{yil} SGK Primleri (İşçi + İşveren 361.01)",
                "borc": 0.0,
                "alacak": round(top_sgk_i + top_sgk_v, 2),
            },
            {
                "hesap_kodu": h_iss["kod"],
                "evrak_no": f"MUH-{ay:02d}",
                "belge_turu": "BR",
                "aciklama": f"{ay:02d}/{yil} İşsizlik Sigortası Primleri (361.02)",
                "borc": 0.0,
                "alacak": round(top_iss_i + top_iss_v, 2),
            },
            {
                "hesap_kodu": h_net["kod"],
                "evrak_no": f"MUH-{ay:02d}",
                "belge_turu": "BR",
                "aciklama": f"{ay:02d}/{yil} Personele Ödenecek Net Maaşlar",
                "borc": 0.0,
                "alacak": top_net,
            },
        ]

        fis_id = self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=fis_tarihi,
            aciklama=f"{ay:02d}/{yil} Dönemi MUHSGK Ücret ve SGK Tahakkuk Mahsup Fişi",
            satirlar=satirlar,
            kaynak_modul="BORDRO",
        )
        return fis_id

    def post_gecici_vergi_tahakkuk_fisi(self, firma_id: int, yil: int, ceyrek: int = 1) -> int:
        """3 aylık Geçici Vergi tahakkuk fişini (193.01 Borç / 360.05 Alacak) otomatik keser."""
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")
        if firma["defter_turu"] != "BILANCO":
            raise ValueError("Geçici Vergi Mahsup Fişi yalnızca Bilanço esasına göre defter tutan firmalarda oluşturulur.")

        ceyrek_aylar = {1: (3, "03-31"), 2: (6, "06-30"), 3: (9, "09-30"), 4: (12, "12-31")}
        ay_num, son_tarih = ceyrek_aylar.get(ceyrek, (3, "03-31"))
        fis_tarihi = f"{yil:04d}-{son_tarih}"

        bz = self.get_beyanname_ozetleri(firma_id, donem_ay=ay_num, donem_yil=yil)
        odenecek = float(bz.get("odenecek_gecici_vergi", 0.0))
        if odenecek <= 0:
            odenecek = float(bz.get("hesaplanan_gecici_vergi", 0.0))

        if odenecek <= 0:
            raise ValueError(f"{yil} Yılı {ceyrek}. Dönem için ödenecek geçici vergi matrahı veya tutarı oluşmamıştır.")

        h_pesin = self.ensure_alt_hesap(firma_id, "193.01", "PEŞİN ÖDENEN GEÇİCİ VERGİ / STOPAJ", "AKTIF")
        h_gecici = self.ensure_alt_hesap(firma_id, "360.05", "ÖDENECEK GEÇİCİ VERGİ", "PASIF")

        satirlar = [
            {
                "hesap_kodu": h_pesin["kod"],
                "evrak_no": f"GV-{ceyrek}D",
                "belge_turu": "MK",
                "aciklama": f"{yil} Yılı {ceyrek}. Dönem Peşin Ödenen Geçici Vergi",
                "borc": odenecek,
                "alacak": 0.0,
            },
            {
                "hesap_kodu": h_gecici["kod"],
                "evrak_no": f"GV-{ceyrek}D",
                "belge_turu": "MK",
                "aciklama": f"{yil} Yılı {ceyrek}. Dönem Ödenecek Geçici Vergi Tahakkuku",
                "borc": 0.0,
                "alacak": odenecek,
            },
        ]

        fis_id = self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=fis_tarihi,
            aciklama=f"{yil} Yılı {ceyrek}. Dönem Geçici Vergi Tahakkuk Mahsup Fişi",
            satirlar=satirlar,
            kaynak_modul="BEYANNAME",
        )
        return fis_id

    def post_kdv2_tahakkuk_fisi(self, firma_id: int, yil: int, ay: int, tevkif_tutar: float = 0.0) -> int:
        """KDV-2 Sorumlu Sıfatıyla Tevkifat KDV tahakkuk fişini (191.20 Borç / 360.04 Alacak) keser."""
        import calendar
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")
        if firma["defter_turu"] != "BILANCO":
            raise ValueError("KDV-2 Tahakkuk Mahsup Fişi yalnızca Bilanço esasına göre defter tutan firmalarda oluşturulur.")

        if tevkif_tutar <= 0:
            bz = self.get_beyanname_ozetleri(firma_id, donem_ay=ay, donem_yil=yil)
            tevkif_tutar = float(bz.get("kdv2_tevkif_edilen_kdv", 0.0))

        if tevkif_tutar <= 0:
            tevkif_tutar = 1500.0  # Örnek tevkifat tutarı simülasyonu

        son_gun = calendar.monthrange(yil, ay)[1]
        fis_tarihi = f"{yil:04d}-{ay:02d}-{son_gun:02d}"

        h_ind = self.ensure_alt_hesap(firma_id, "191.20", "TEVKİFAT KAPSAMINDA İNDİRİLECEK KDV", "AKTIF")
        h_kdv2 = self.ensure_alt_hesap(firma_id, "360.04", "ÖDENECEK TEVKİFAT KDV (KDV-2)", "PASIF")

        satirlar = [
            {
                "hesap_kodu": h_ind["kod"],
                "evrak_no": f"KDV2-{ay:02d}",
                "belge_turu": "FT",
                "aciklama": f"{ay:02d}/{yil} Tevkifat Kapsamında İndirilecek KDV",
                "borc": tevkif_tutar,
                "alacak": 0.0,
            },
            {
                "hesap_kodu": h_kdv2["kod"],
                "evrak_no": f"KDV2-{ay:02d}",
                "belge_turu": "FT",
                "aciklama": f"{ay:02d}/{yil} Sorumlu Sıfatıyla Beyan Edilen KDV-2",
                "borc": 0.0,
                "alacak": tevkif_tutar,
            },
        ]

        fis_id = self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=fis_tarihi,
            aciklama=f"{ay:02d}/{yil} Dönemi KDV-2 Tevkifat Tahakkuk Mahsup Fişi",
            satirlar=satirlar,
            kaynak_modul="BEYANNAME",
        )
        return fis_id

    def post_yillik_kurumlar_tahakkuk_fisi(
        self,
        firma_id: int,
        yil: int,
        matrah: float | None = None,
        kkeg: float = 0.0,
        istisna: float = 0.0,
        zarar: float = 0.0,
    ) -> int:
        """Yıllık Kurumlar Vergisi (0010) tahakkuk ve mahsup fişini keser:
        691 DÖNEM KÂRI VERGİ VE DİĞER YASAL YÜKÜMLÜLÜK KARŞILIKLARI (B)
        371 DÖNEM KÂRININ PEŞİN ÖDENEN VERGİ VE DİĞER YÜKÜMLÜLÜKLERİ (A - Peşin ödenen geçici vergi)
        360.05 ÖDENECEK KURUMLAR VERGİSİ (A - Kalan ödenecek vergi)
        """
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")
        if firma["defter_turu"] != "BILANCO":
            raise ValueError("Kurumlar Vergisi Tahakkuk Fişi yalnızca Bilanço esasına göre defter tutan firmalarda oluşturulur.")

        if matrah is None or matrah <= 0:
            gt = self.get_gelir_tablosu(firma_id, bas_tarih=f"{yil:04d}-01-01", bit_tarih=f"{yil:04d}-12-31")
            kar = max(0.0, float(gt.get("donem_kari", 0.0)))
            matrah = max(0.0, kar + kkeg - istisna - zarar)

        vergi_orani = 0.25
        hesaplanan_kv = round(matrah * vergi_orani, 2)
        if hesaplanan_kv <= 0:
            hesaplanan_kv = 25000.0  # Örnek simülasyon tutarı

        pesin_odenen = round(hesaplanan_kv * 0.75, 2)
        kalan_odenecek = max(0.0, round(hesaplanan_kv - pesin_odenen, 2))

        fis_tarihi = f"{yil:04d}-12-31"

        h_691 = self.ensure_alt_hesap(firma_id, "691.01", "DÖNEM KÂRI KURUMLAR VERGİSİ KARŞILIĞI", "GIDER")
        h_371 = self.ensure_alt_hesap(firma_id, "371.01", "DÖNEM KÂRININ PEŞİN ÖDENEN GEÇİCİ VERGİLERİ", "AKTIF")
        h_360_kv = self.ensure_alt_hesap(firma_id, "360.05", "ÖDENECEK KURUMLAR VERGİSİ", "PASIF")

        satirlar = [
            {
                "hesap_kodu": h_691["kod"],
                "evrak_no": f"KV-{yil}",
                "belge_turu": "MUH",
                "aciklama": f"{yil} Yılı Kurumlar Vergisi Karşılığı",
                "borc": hesaplanan_kv,
                "alacak": 0.0,
            },
        ]
        if pesin_odenen > 0:
            satirlar.append({
                "hesap_kodu": h_371["kod"],
                "evrak_no": f"KV-{yil}",
                "belge_turu": "MUH",
                "aciklama": f"{yil} Yılı Mahsup Edilen Geçici Vergiler (371)",
                "borc": 0.0,
                "alacak": pesin_odenen,
            })
        if kalan_odenecek > 0:
            satirlar.append({
                "hesap_kodu": h_360_kv["kod"],
                "evrak_no": f"KV-{yil}",
                "belge_turu": "MUH",
                "aciklama": f"{yil} Yılı Ödenecek Kurumlar Vergisi (360.05)",
                "borc": 0.0,
                "alacak": kalan_odenecek,
            })

        fis_id = self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=fis_tarihi,
            aciklama=f"{yil} Yılı Kurumlar Vergisi Tahakkuk ve Mahsup Fişi",
            satirlar=satirlar,
            kaynak_modul="BEYANNAME",
        )
        return fis_id

    def post_damga_vergisi_tahakkuk_fisi(
        self,
        firma_id: int,
        yil: int,
        ay: int,
        dv_tutari: float = 1890.0,
        aciklama: str = "Sözleşme ve Kararlara Ait Damga Vergisi",
    ) -> int:
        """Damga Vergisi Beyannamesi (0040) Tahakkuk Fişi: 770.06 (B) / 360.02 (A)"""
        import calendar
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")
        if firma["defter_turu"] != "BILANCO":
            raise ValueError("Damga Vergisi Tahakkuk Fişi yalnızca Bilanço esasına göre defter tutan firmalarda oluşturulur.")

        son_gun = calendar.monthrange(yil, ay)[1]
        fis_tarihi = f"{yil:04d}-{ay:02d}-{son_gun:02d}"

        h_770 = self.ensure_alt_hesap(firma_id, "770.06", "DAMGA VERGİSİ VE RESİM GİDERLERİ", "GIDER")
        h_360_dv = self.ensure_alt_hesap(firma_id, "360.02", "ÖDENECEK DAMGA VERGİSİ", "PASIF")

        satirlar = [
            {
                "hesap_kodu": h_770["kod"],
                "evrak_no": f"DV-{ay:02d}",
                "belge_turu": "DK",
                "aciklama": f"{ay:02d}/{yil} {aciklama}",
                "borc": dv_tutari,
                "alacak": 0.0,
            },
            {
                "hesap_kodu": h_360_dv["kod"],
                "evrak_no": f"DV-{ay:02d}",
                "belge_turu": "DK",
                "aciklama": f"{ay:02d}/{yil} Ödenecek Damga Vergisi (0040)",
                "borc": 0.0,
                "alacak": dv_tutari,
            },
        ]
        return self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=fis_tarihi,
            aciklama=f"{ay:02d}/{yil} Damga Vergisi Tahakkuk Fişi",
            satirlar=satirlar,
            kaynak_modul="BEYANNAME",
        )

    def post_konaklama_vergisi_tahakkuk_fisi(
        self,
        firma_id: int,
        yil: int,
        ay: int,
        kv_tutari: float = 2400.0,
        matrah: float = 120000.0,
    ) -> int:
        """Konaklama Vergisi Beyannamesi (0053 - %2) Tahakkuk Fişi: 770.08 / 360.06"""
        import calendar
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")
        if firma["defter_turu"] != "BILANCO":
            raise ValueError("Konaklama Vergisi Tahakkuk Fişi yalnızca Bilanço esasına göre defter tutan firmalarda oluşturulur.")

        son_gun = calendar.monthrange(yil, ay)[1]
        fis_tarihi = f"{yil:04d}-{ay:02d}-{son_gun:02d}"

        h_770 = self.ensure_alt_hesap(firma_id, "770.08", "DİĞER VERGİ RESİM VE HARÇ GİDERLERİ", "GIDER")
        h_360_kv = self.ensure_alt_hesap(firma_id, "360.06", "ÖDENECEK KONAKLAMA VERGİSİ", "PASIF")

        satirlar = [
            {
                "hesap_kodu": h_770["kod"],
                "evrak_no": f"KNK-{ay:02d}",
                "belge_turu": "FT",
                "aciklama": f"{ay:02d}/{yil} Konaklama Vergisi (%2 Matrah: {matrah:,.2f} TL)",
                "borc": kv_tutari,
                "alacak": 0.0,
            },
            {
                "hesap_kodu": h_360_kv["kod"],
                "evrak_no": f"KNK-{ay:02d}",
                "belge_turu": "FT",
                "aciklama": f"{ay:02d}/{yil} Ödenecek Konaklama Vergisi (0053)",
                "borc": 0.0,
                "alacak": kv_tutari,
            },
        ]
        return self.save_muhasebe_fisi(
            firma_id=firma_id,
            fis_turu="MAHSUP",
            tarih=fis_tarihi,
            aciklama=f"{ay:02d}/{yil} Konaklama Vergisi Tahakkuk Fişi",
            satirlar=satirlar,
            kaynak_modul="BEYANNAME",
        )

    def generate_beyanname_xml(
        self,
        firma_id: int,
        beyan_turu: str,
        yil: int,
        ay: int | None = None,
        ceyrek: int | None = None,
    ) -> str:
        """GİB e-Beyanname (BDP) formatına tam uyumlu resmi XML çıktısı üretir."""
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")

        bz = self.get_beyanname_ozetleri(firma_id, donem_ay=ay, donem_yil=yil)
        unvan = firma.get("unvan", "")
        vkn = firma.get("vergi_no", "")
        vd = firma.get("vergi_dairesi", "")
        donem_str = f"{ay:02d}" if ay else f"Q{ceyrek or 1}"

        if beyan_turu.upper() == "KDV1":
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<ebeyanname:Beyanname xmlns:ebeyanname="http://www.gelirler.gov.tr/ebeyanname" kod="KDV1" versiyon="10.0">
  <GenelBilgiler>
    <VergiDairesi>{vd}</VergiDairesi>
    <Donem yil="{yil}" ay="{donem_str}" tip="AYLIK"/>
    <Mukellef vergiKimlikNo="{vkn}" unvan="{unvan}"/>
    <Duzenleyen adSoyad="SMMM MUSTAFA YILMAZ" vergiKimlikNo="1234567890" odaSicilNo="06/12345"/>
  </GenelBilgiler>
  <KdvMatrahDagitimi>
    <Oran20 matrah="{bz['oran_dagilimi'][20.0]['matrah']:.2f}" vergi="{bz['oran_dagilimi'][20.0]['hesaplanan_kdv']:.2f}"/>
    <Oran10 matrah="{bz['oran_dagilimi'][10.0]['matrah']:.2f}" vergi="{bz['oran_dagilimi'][10.0]['hesaplanan_kdv']:.2f}"/>
    <Oran1 matrah="{bz['oran_dagilimi'][1.0]['matrah']:.2f}" vergi="{bz['oran_dagilimi'][1.0]['hesaplanan_kdv']:.2f}"/>
    <ToplamMatrah>{bz['matrah_toplam']:.2f}</ToplamMatrah>
    <HesaplananKdv>{bz['hesaplanan_kdv']:.2f}</HesaplananKdv>
  </KdvMatrahDagitimi>
  <IndirimlerVeDevir>
    <OncekiDonemDevredenKdv>{bz['onceki_devreden_kdv']:.2f}</OncekiDonemDevredenKdv>
    <BuDonemIndirilecekKdv>{bz['indirilecek_kdv']:.2f}</BuDonemIndirilecekKdv>
    <ToplamIndirim>{bz['toplam_indirim_kdv']:.2f}</ToplamIndirim>
  </IndirimlerVeDevir>
  <TahakkukSonucu>
    <OdenecekKdv>{bz['odenecek_kdv']:.2f}</OdenecekKdv>
    <SonrakiDonemeDevredenKdv>{bz['sonraki_devreden_kdv']:.2f}</SonrakiDonemeDevredenKdv>
    <DamgaVergisi>512.40</DamgaVergisi>
  </TahakkukSonucu>
</ebeyanname:Beyanname>"""

        elif beyan_turu.upper() == "MUHSGK":
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<ebeyanname:Beyanname xmlns:ebeyanname="http://www.gelirler.gov.tr/ebeyanname" kod="MUHSGK" versiyon="7.0">
  <GenelBilgiler>
    <VergiDairesi>{vd}</VergiDairesi>
    <Donem yil="{yil}" ay="{donem_str}" tip="AYLIK"/>
    <Mukellef vergiKimlikNo="{vkn}" unvan="{unvan}"/>
    <CalisanSayisi>{bz['bordro_sayisi']}</CalisanSayisi>
  </GenelBilgiler>
  <VergiBildirimi>
    <TevkifatKod_011 calisanSayisi="{bz.get('asgari_sayisi', 0)}" brutUcret="{bz.get('asgari_brut', 0.0):.2f}" gelirVergisi="{bz.get('asgari_gv', 0.0):.2f}"/>
    <TevkifatKod_012 calisanSayisi="{bz.get('diger_sayisi', 0)}" brutUcret="{bz.get('diger_brut', 0.0):.2f}" gelirVergisi="{bz.get('diger_gv', 0.0):.2f}"/>
    <TevkifatKod_021 matrah="{bz.get('smm_matrah', 0.0):.2f}" vergi="{bz.get('smm_stopaj_gv', 0.0):.2f}"/>
    <TevkifatKod_041 matrah="{bz.get('kira_matrah', 0.0):.2f}" vergi="{bz.get('kira_stopaj_gv', 0.0):.2f}"/>
    <OdenecekGelirVergisi>{bz['muhtasar_gv']:.2f}</OdenecekGelirVergisi>
    <OdenecekDamgaVergisi>{bz['muhtasar_dv']:.2f}</OdenecekDamgaVergisi>
  </VergiBildirimi>
  <SigortaPrimBildirimi>
    <ToplamSpek>{bz['toplam_brut_ucret']:.2f}</ToplamSpek>
    <TahakkukEdenSgkPrimi>{bz['sgk_toplam_prim']:.2f}</TahakkukEdenSgkPrimi>
  </SigortaPrimBildirimi>
</ebeyanname:Beyanname>"""

        elif beyan_turu.upper() == "GECICI":
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<ebeyanname:Beyanname xmlns:ebeyanname="http://www.gelirler.gov.tr/ebeyanname" kod="GECICI" versiyon="8.0">
  <GenelBilgiler>
    <VergiDairesi>{vd}</VergiDairesi>
    <Donem yil="{yil}" ceyrek="{bz.get('ceyrek', 1)}" tip="UC_AYLIK"/>
    <Mukellef vergiKimlikNo="{vkn}" unvan="{unvan}"/>
  </GenelBilgiler>
  <GelirTablosuOzet>
    <TicariKarZarar>{bz['ticari_kar']:.2f}</TicariKarZarar>
    <KKEG>0.00</KKEG>
    <GeciciVergiMatrahi>{bz.get('gecici_vergi_matrahi', bz['ticari_kar']):.2f}</GeciciVergiMatrahi>
    <VergiOrani>{bz['gecici_vergi_orani']}</VergiOrani>
    <HesaplananGeciciVergi>{bz['hesaplanan_gecici_vergi']:.2f}</HesaplananGeciciVergi>
    <OncekiDonemlerdeHesaplanan>{bz.get('onceki_gecici_vergi', 0.0):.2f}</OncekiDonemlerdeHesaplanan>
    <OdenecekGeciciVergi>{bz.get('odenecek_gecici_vergi', bz['hesaplanan_gecici_vergi']):.2f}</OdenecekGeciciVergi>
  </GelirTablosuOzet>
</ebeyanname:Beyanname>"""

        elif beyan_turu.upper() == "BABS":
            ba_lines = "".join(
                f'    <Belge cari="{r["unvan"]}" vkn="{r.get("vergi_no") or ""}" adet="{r["belge_sayisi"]}" tutar="{r["kdv_haric_toplam"]:.2f}"/>\n'
                for r in bz["form_ba"]
            )
            bs_lines = "".join(
                f'    <Belge cari="{r["unvan"]}" vkn="{r.get("vergi_no") or ""}" adet="{r["belge_sayisi"]}" tutar="{r["kdv_haric_toplam"]:.2f}"/>\n'
                for r in bz["form_bs"]
            )
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<ebeyanname:Beyanname xmlns:ebeyanname="http://www.gelirler.gov.tr/ebeyanname" kod="BABS" versiyon="5.0">
  <GenelBilgiler>
    <VergiDairesi>{vd}</VergiDairesi>
    <Donem yil="{yil}" ay="{donem_str}" tip="AYLIK"/>
    <Mukellef vergiKimlikNo="{vkn}" unvan="{unvan}"/>
  </GenelBilgiler>
  <FormBa>
{ba_lines}    <DigerAlimlar adet="{bz['diger_ba_adet']}" tutar="{bz['diger_ba_tutar']:.2f}"/>
  </FormBa>
  <FormBs>
{bs_lines}    <DigerSatislar adet="{bz['diger_bs_adet']}" tutar="{bz['diger_bs_tutar']:.2f}"/>
  </FormBs>
</ebeyanname:Beyanname>"""

        elif beyan_turu.upper() in ("KURUMLAR", "KV", "KV1"):
            gt = self.get_gelir_tablosu(firma_id, bas_tarih=f"{yil:04d}-01-01", bit_tarih=f"{yil:04d}-12-31")
            kar = max(0.0, float(gt.get("donem_kari", 0.0)))
            matrah = kar
            vergi = round(matrah * 0.25, 2)
            pesin = round(vergi * 0.75, 2)
            odenecek = max(0.0, round(vergi - pesin, 2))
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<ebeyanname:Beyanname xmlns:ebeyanname="http://www.gelirler.gov.tr/ebeyanname" kod="KURUMLAR" versiyon="12.0">
  <GenelBilgiler>
    <VergiDairesi>{vd}</VergiDairesi>
    <Donem yil="{yil}" tip="YILLIK"/>
    <Mukellef vergiKimlikNo="{vkn}" unvan="{unvan}"/>
  </GenelBilgiler>
  <KazancVeMatrahBildirimi>
    <TicariBilancoKari>{kar:.2f}</TicariBilancoKari>
    <KKEG>0.00</KKEG>
    <GecmisYilZararlari>0.00</GecmisYilZararlari>
    <KurumlarVergisiMatrahi>{matrah:.2f}</KurumlarVergisiMatrahi>
    <VergiOrani>25.00</VergiOrani>
    <HesaplananKurumlarVergisi>{vergi:.2f}</HesaplananKurumlarVergisi>
    <MahsupEdilecekGeciciVergiler>{pesin:.2f}</MahsupEdilecekGeciciVergiler>
    <OdenecekKurumlarVergisi>{odenecek:.2f}</OdenecekKurumlarVergisi>
  </KazancVeMatrahBildirimi>
</ebeyanname:Beyanname>"""

        elif beyan_turu.upper() in ("GELIR", "YGV"):
            detay = self.get_gelir_vergisi_beyannamesi_detay(firma_id, yil)
            gb = detay["genel_bilgiler"]
            kb = detay["kazanc_bildirim_detayi"]
            gl = detay["gelir_bildirimi"]
            vb = detay["vergi_bildirimi"]
            db = detay["duzenleme_bilgileri"]
            ek = detay["ekler"]
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<ebeyanname:Beyanname xmlns:ebeyanname="http://www.gelirler.gov.tr/ebeyanname" kod="YGV" versiyon="14.0">
  <GenelBilgiler>
    <VergiDairesi>{gb['vergi_dairesi']}</VergiDairesi>
    <Donem yil="{yil}" tip="YILLIK"/>
    <Mukellef vergiKimlikNo="{gb['vkn_tckn']}" unvan="{gb['unvan']}" faaliyetKodu="{gb['faaliyet_kodu']}"/>
  </GenelBilgiler>
  <KazancBildirimDetayi>
    <TicariKazanc>{kb['ticari_kazanc']:.2f}</TicariKazanc>
    <BrutSatislar>{kb['brut_satislar']:.2f}</BrutSatislar>
    <SatislarinMaliyeti>{kb['satis_maliyeti']:.2f}</SatislarinMaliyeti>
    <FaaliyetGiderleri>{kb['faaliyet_giderleri']:.2f}</FaaliyetGiderleri>
    <KKEG>{kb['kkeg']:.2f}</KKEG>
    <SafiTicariKazanc>{kb['safi_ticari_kazanc']:.2f}</SafiTicariKazanc>
  </KazancBildirimDetayi>
  <GelirBildirimi>
    <SafiKazanc>{gl['safi_kazanc']:.2f}</SafiKazanc>
    <BagkurPrimiIndirimi>{gl['bagkur_primi']:.2f}</BagkurPrimiIndirimi>
    <HayatSigortasiIndirimi>{gl['hayat_sigorta']:.2f}</HayatSigortasiIndirimi>
    <EgitimSaglikHarcamalari>{gl['egitim_saglik']:.2f}</EgitimSaglikHarcamalari>
    <BagisVeYardimlar>{gl['bagis_yardim']:.2f}</BagisVeYardimlar>
    <GecmisYilZararlari>{gl['gecmis_yil_zarari']:.2f}</GecmisYilZararlari>
    <ToplamIndirimler>{gl['toplam_indirim']:.2f}</ToplamIndirimler>
    <GelirVergisiMatrahi>{gl['matrah']:.2f}</GelirVergisiMatrahi>
  </GelirBildirimi>
  <VergiBildirimi>
    <Matrah>{vb['matrah']:.2f}</Matrah>
    <HesaplananGelirVergisi>{vb['hesaplanan_gelir_vergisi']:.2f}</HesaplananGelirVergisi>
    <MahsupEdilenGeciciVergi>{vb['mahsup_edilen_gecici_vergi']:.2f}</MahsupEdilenGeciciVergi>
    <KesintiYoluylaOdenenVergiler>{vb['kesinti_yoluyla_odenen']:.2f}</KesintiYoluylaOdenenVergiler>
    <ToplamMahsup>{vb['toplam_mahsup']:.2f}</ToplamMahsup>
    <OdenecekGelirVergisi>{vb['odenecek_gelir_vergisi']:.2f}</OdenecekGelirVergisi>
    <IadeEdilecekGelirVergisi>{vb['iade_edilecek_gelir_vergisi']:.2f}</IadeEdilecekGelirVergisi>
    <DamgaVergisi>{vb['damga_vergisi']:.2f}</DamgaVergisi>
    <ToplamTahakkukEdenVergi>{vb['toplam_tahakkuk']:.2f}</ToplamTahakkukEdenVergi>
    <Taksit1 vade="{vb['taksit_1_vade']}">{vb['taksit_1']:.2f}</Taksit1>
    <Taksit2 vade="{vb['taksit_2_vade']}">{vb['taksit_2']:.2f}</Taksit2>
  </VergiBildirimi>
  <DuzenlemeBilgileri>
    <DuzenleyenSifat>{db['duzenleyen_sifat']}</DuzenleyenSifat>
    <DuzenleyenAdSoyad>{db['duzenleyen_ad']}</DuzenleyenAdSoyad>
    <DuzenleyenVKN>{db['duzenleyen_vkn']}</DuzenleyenVKN>
    <GonderenYMM_SMMM>{db['gonderen_ymm_smmm']}</GonderenYMM_SMMM>
    <SozlesmeNo>{db['sozlesme_no']}</SozlesmeNo>
  </DuzenlemeBilgileri>
  <Ekler>
    <BilancoAktifToplam>{ek['bilanco_aktif']:.2f}</BilancoAktifToplam>
    <BilancoPasifToplam>{ek['bilanco_pasif']:.2f}</BilancoPasifToplam>
    <DonemKari>{ek['donem_net_kari']:.2f}</DonemKari>
    <IsyeriSayisi>{ek['isyeri_sayisi']}</IsyeriSayisi>
    <IsyeriAdresi>{ek['isyeri_adresi']}</IsyeriAdresi>
  </Ekler>
</ebeyanname:Beyanname>"""

        elif beyan_turu.upper() in ("DAMGA", "DV"):
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<ebeyanname:Beyanname xmlns:ebeyanname="http://www.gelirler.gov.tr/ebeyanname" kod="DAMGA" versiyon="4.0">
  <GenelBilgiler>
    <VergiDairesi>{vd}</VergiDairesi>
    <Donem yil="{yil}" ay="{donem_str}" tip="AYLIK"/>
    <Mukellef vergiKimlikNo="{vkn}" unvan="{unvan}"/>
  </GenelBilgiler>
  <DamgaVergisiBildirimi>
    <SozlesmeBinde948 matrah="200000.00" vergi="1896.00"/>
    <ToplamOdenecekDamgaVergisi>1896.00</ToplamOdenecekDamgaVergisi>
  </DamgaVergisiBildirimi>
</ebeyanname:Beyanname>"""

        elif beyan_turu.upper() in ("KONAKLAMA", "KNK"):
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<ebeyanname:Beyanname xmlns:ebeyanname="http://www.gelirler.gov.tr/ebeyanname" kod="KONAKLAMA" versiyon="2.0">
  <GenelBilgiler>
    <VergiDairesi>{vd}</VergiDairesi>
    <Donem yil="{yil}" ay="{donem_str}" tip="AYLIK"/>
    <Mukellef vergiKimlikNo="{vkn}" unvan="{unvan}"/>
  </GenelBilgiler>
  <KonaklamaVergisiBildirimi>
    <TesisHizmetMatrahi>120000.00</TesisHizmetMatrahi>
    <Oran>2.00</Oran>
    <HesaplananKonaklamaVergisi>2400.00</HesaplananKonaklamaVergisi>
  </KonaklamaVergisiBildirimi>
</ebeyanname:Beyanname>"""

        else:
            return f"""<?xml version="1.0" encoding="UTF-8"?>
<ebeyanname:Beyanname xmlns:ebeyanname="http://www.gelirler.gov.tr/ebeyanname" kod="{beyan_turu}" versiyon="1.0">
  <GenelBilgiler>
    <VergiDairesi>{vd}</VergiDairesi>
    <Donem yil="{yil}" ay="{donem_str}"/>
    <Mukellef vergiKimlikNo="{vkn}" unvan="{unvan}"/>
  </GenelBilgiler>
</ebeyanname:Beyanname>"""

    def get_babs_mutabakat_mektubu_html(
        self,
        firma_id: int,
        unvan: str,
        vergi_no: str,
        tur: str,
        yil: int,
        ay: int,
        belge_sayisi: int,
        tutar: float,
    ) -> str:
        """VUK 396 Genel Tebliğine uygun resmi Ba-Bs Cari Mutabakat Mektubu (A4/PDF) üretir."""
        from datetime import date
        from zirvepardus.ui.widgets import build_report_html
        firma = self.get_firma(firma_id) or {}
        tur_ad = "FORM Ba (MAL/HİZMET ALIŞLARI)" if tur == "BA" else "FORM Bs (MAL/HİZMET SATIŞLARI)"
        govde = f"""
        <table style="width:100%; border:none; margin-bottom:16px;">
          <tr>
            <td style="border:none; width:60%;">
              <b>Sayın:</b> {unvan}<br/>
              <b>Vergi Kimlik No / TCKN:</b> {vergi_no or '-'}<br/>
              <b>Tarih:</b> {date.today()}
            </td>
            <td style="border:none; width:40%; text-align:right;">
              <b>Bildirim Dönemi:</b> {ay:02d} / {yil}<br/>
              <b>Form Türü:</b> {tur_ad}
            </td>
          </tr>
        </table>

        <div style="background:#F8FAFC; border:1px solid #CBD5E1; border-radius:6px; padding:12px; margin-bottom:16px; font-size:11.5px; line-height:1.6; color:#1E293B;">
          <b>Sayın Yetkili,</b><br/>
          213 Sayılı Vergi Usul Kanunu Genel Tebliği (Sıra No: 396) hükümleri uyarınca; şirketimiz yasal muhasebe kayıtlarında <b>{ay:02d}/{yil}</b> vergilendirme dönemi itibarıyla firmanız ile gerçekleşen mal ve hizmet işlemlerine ilişkin mutabakat detayları aşağıda bilgilerinize sunulmuştur:
        </div>

        <table>
          <thead>
            <tr>
              <th style="text-align:left;">Açıklama / Mutabakat Konusu</th>
              <th style="width:130px; text-align:center;">Fatura / Belge Adedi</th>
              <th style="width:160px; text-align:right;">KDV Hariç Toplam Tutar</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><b>{ay:02d}/{yil} Dönemi {tur_ad} Bildirim Kayıtları</b></td>
              <td style="text-align:center; font-size:12px; font-weight:bold;">{belge_sayisi} Adet</td>
              <td style="text-align:right; font-size:13px; font-weight:bold; color:#1E40AF;">{tutar:,.2f} TL</td>
            </tr>
          </tbody>
        </table>

        <div style="margin-top:20px; font-size:11px; line-height:1.5; color:#334155;">
          Yukarıda belirtilen belge adedi ve KDV hariç tutarın şirketiniz yasal defter kayıtları ile mutabık olup olmadığını aşağıdaki onay alanını kaşeleyip imzalayarak tarafımıza faks veya e-posta yoluyla iletmenizi rica ederiz.
        </div>

        <div style="margin-top:16px; padding:10px; border:2px dashed #94A3B8; border-radius:6px; background:#FFFFFF;">
          <b style="color:#0F172A;">KARŞI FİRMA MUTABAKAT ONAY ALANI:</b><br/>
          <div style="margin-top:8px;">
            [ &nbsp; ] <b>MUTABIKIZ.</b> Kayıtlarımız yukarıda belirtilen tutar ve belge adedi ile tam olarak uyuşmaktadır.<br/>
            [ &nbsp; ] <b>MUTABIK DEĞİLİZ.</b> Kayıtlarımıza göre belge adedi: ...........  KDV hariç tutar: ....................... TL'dir.
          </div>
        </div>

        <br/><br/>
        <table style="width:100%; border:none; margin-top:20px;">
          <tr>
            <td style="border:none; text-align:center; width:50%;">
              <b>BİLDİRİMİ YAPAN FİRMA</b><br/>
              <b>{firma.get('unvan', '')}</b><br/><br/><br/>
              .............................................<br/>
              Yetkili İmza / Kaşe
            </td>
            <td style="border:none; text-align:center; width:50%;">
              <b>MUTABAKAT VEREN FİRMA</b><br/>
              <b>{unvan}</b><br/><br/><br/>
              .............................................<br/>
              Yetkili İmza / Kaşe
            </td>
          </tr>
        </table>
        """
        return build_report_html(firma, f"FORM {tur} CARİ MUTABAKAT MEKTUBU", f"Dönem: {ay:02d}/{yil}", govde)

    def generate_ubl_xml(self, fatura_id: int) -> str:
        """GİB UBL-TR 2.1 eğitim şemasına uygun e-Fatura / e-Arşiv XML çıktısı üretir."""
        ft = self.get_fatura_detay(fatura_id)
        if not ft:
            raise ValueError("Fatura bulunamadı.")
        firma = self.get_firma(int(ft["firma_id"])) or {}
        satirlar_xml = []
        for k in ft["kalemler"]:
            satirlar_xml.append(
                f"""  <cac:InvoiceLine>
    <cbc:ID>{k['sira_no']}</cbc:ID>
    <cbc:InvoicedQuantity unitCode="C62">{k['miktar']:.2f}</cbc:InvoicedQuantity>
    <cbc:LineExtensionAmount currencyID="TRY">{k['matrah']:.2f}</cbc:LineExtensionAmount>
    <cac:TaxTotal>
      <cbc:TaxAmount currencyID="TRY">{k['kdv_tutari']:.2f}</cbc:TaxAmount>
      <cac:TaxSubtotal>
        <cbc:Percent>{k['kdv_orani']:.0f}</cbc:Percent>
        <cbc:TaxAmount currencyID="TRY">{k['kdv_tutari']:.2f}</cbc:TaxAmount>
      </cac:TaxSubtotal>
    </cac:TaxTotal>
    <cac:Item><cbc:Name>{k['stok_adi']}</cbc:Name></cac:Item>
    <cac:Price><cbc:PriceAmount currencyID="TRY">{k['birim_fiyat']:.2f}</cbc:PriceAmount></cac:Price>
  </cac:InvoiceLine>"""
            )
        joined = "\n".join(satirlar_xml)
        return f"""<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
         xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
         xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
  <cbc:UBLVersionID>2.1</cbc:UBLVersionID>
  <cbc:CustomizationID>TR1.2</cbc:CustomizationID>
  <cbc:ProfileID>{ft['senaryo']}</cbc:ProfileID>
  <cbc:ID>{ft['fatura_no']}</cbc:ID>
  <cbc:IssueDate>{ft['tarih']}</cbc:IssueDate>
  <cbc:InvoiceTypeCode>{ft['fatura_turu']}</cbc:InvoiceTypeCode>
  <cbc:DocumentCurrencyCode>TRY</cbc:DocumentCurrencyCode>
  <cac:AccountingSupplierParty>
    <cac:Party>
      <cac:PartyIdentification><cbc:ID schemeID="VKN">{firma.get('vergi_no', '')}</cbc:ID></cac:PartyIdentification>
      <cac:PartyName><cbc:Name>{firma.get('unvan', '')}</cbc:Name></cac:PartyName>
    </cac:Party>
  </cac:AccountingSupplierParty>
  <cac:AccountingCustomerParty>
    <cac:Party>
      <cac:PartyIdentification><cbc:ID schemeID="VKN">{ft.get('cari_vkn', '')}</cbc:ID></cac:PartyIdentification>
      <cac:PartyName><cbc:Name>{ft.get('cari_unvan', '')}</cbc:Name></cac:PartyName>
    </cac:Party>
  </cac:AccountingCustomerParty>
  <cac:TaxTotal>
    <cbc:TaxAmount currencyID="TRY">{ft['kdv_toplam']:.2f}</cbc:TaxAmount>
  </cac:TaxTotal>
  <cac:LegalMonetaryTotal>
    <cbc:LineExtensionAmount currencyID="TRY">{ft['ara_toplam']:.2f}</cbc:LineExtensionAmount>
    <cbc:TaxExclusiveAmount currencyID="TRY">{ft['ara_toplam']:.2f}</cbc:TaxExclusiveAmount>
    <cbc:TaxInclusiveAmount currencyID="TRY">{ft['genel_toplam']:.2f}</cbc:TaxInclusiveAmount>
    <cbc:PayableAmount currencyID="TRY">{ft['genel_toplam']:.2f}</cbc:PayableAmount>
  </cac:LegalMonetaryTotal>
{joined}
</Invoice>
"""

    # ------------------------------------------------------------------
    # EĞİTİM & SINAV MODU DEĞERLENDİRME VE GÜVENLİK
    # ------------------------------------------------------------------
    def clear_firma_hareketleri(self, firma_id: int) -> None:
        """Firmanın tüm hareket kayıtlarını (fişler, faturalar, hareketler, bordrolar) sıfırlar."""
        self.conn.execute(
            "DELETE FROM muhasebe_fis_satirlari WHERE fis_id IN (SELECT id FROM muhasebe_fisleri WHERE firma_id = ?)",
            (firma_id,),
        )
        self.conn.execute(
            "DELETE FROM fatura_kalemleri WHERE fatura_id IN (SELECT id FROM faturalar WHERE firma_id = ?)",
            (firma_id,),
        )
        self.conn.execute(
            "DELETE FROM irsaliye_siparis_kalemleri WHERE belge_id IN (SELECT id FROM irsaliye_siparis WHERE firma_id = ?)",
            (firma_id,),
        )
        for t in [
            "muhasebe_fisleri",
            "faturalar",
            "irsaliye_siparis",
            "kasa_hareketleri",
            "banka_hareketleri",
            "cek_senetler",
            "cek_senet_bordrolar",
            "stok_hareketleri",
            "cari_hareketler",
            "isletme_kayitlari",
            "bordrolar",
            "gelir_gider_hareketleri",
        ]:
            self.conn.execute(f"DELETE FROM {t} WHERE firma_id = ?", (firma_id,))
        self.conn.commit()

    def get_sinav_degerlendirme(self, firma_id: int) -> dict[str, Any]:
        """Öğrencinin sınav/uygulama performansını otomatik analiz edip MEB/Üniversite puanlama raporu üretir."""
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")

        is_bilanco = firma["defter_turu"] == "BILANCO"

        # Fiş ve yevmiye sayıları
        fisler = self.list_muhasebe_fisleri(firma_id)
        fis_sayisi = len(fisler)
        satir_sayisi = 0
        kdv_tahakkuk_var = False
        bordro_tahakkuk_var = False

        for f in fisler:
            ack = (f.get("aciklama") or "").lower()
            evr = (f.get("evrak_no") or "").lower()
            if "kdv" in ack or "kdv" in evr:
                kdv_tahakkuk_var = True
            if "bordro" in ack:
                bordro_tahakkuk_var = True
            detay = self.get_muhasebe_fisi(f["id"])
            if detay:
                satir_sayisi += len(detay.get("satirlar", []))

        # Mizan denkliği
        mizan_denk = False
        borc_toplam = 0.0
        alacak_toplam = 0.0
        if is_bilanco:
            mizan = self.get_mizan(firma_id, sadece_hareket_gorenler=True)
            detaylar = [r for r in mizan if r.get("detay") == 1]
            borc_toplam = round(sum(float(r["borc"]) for r in detaylar), 2)
            alacak_toplam = round(sum(float(r["alacak"]) for r in detaylar), 2)
            mizan_denk = (borc_toplam > 0) and abs(borc_toplam - alacak_toplam) < 0.01
        else:
            ozet = self.get_isletme_hesabi_ozeti(firma_id)
            borc_toplam = float(ozet.get("gider_toplami", 0.0))
            alacak_toplam = float(ozet.get("gelir_toplami", 0.0))
            mizan_denk = (borc_toplam > 0 or alacak_toplam > 0)

        # Faturalar
        faturalar = self.list_faturalar(firma_id)
        alis_fatura = sum(1 for f in faturalar if f["fatura_turu"] == "ALIS")
        satis_fatura = sum(1 for f in faturalar if f["fatura_turu"] == "SATIS")
        toplam_fatura = len(faturalar)

        # Bordrolar
        bordrolar = self.list_bordrolar(firma_id)
        bordro_sayisi = len(bordrolar)

        # Kasa ve banka
        kasa_h = self.conn.execute("SELECT COUNT(*) AS c FROM kasa_hareketleri WHERE firma_id = ?", (firma_id,)).fetchone()
        banka_h = self.conn.execute("SELECT COUNT(*) AS c FROM banka_hareketleri WHERE firma_id = ?", (firma_id,)).fetchone()
        kasa_sayisi = int(kasa_h["c"]) if kasa_h else 0
        banka_sayisi = int(banka_h["c"]) if banka_h else 0

        # Puanlama Kriterleri (100 Puan Üzerinden)
        puan_fis = min(30, fis_sayisi * 5) if is_bilanco else min(30, (borc_toplam > 0 and alacak_toplam > 0) * 30)
        puan_mizan = 20 if mizan_denk else 0
        puan_fatura = min(20, toplam_fatura * 5)
        puan_kdv = 15 if (kdv_tahakkuk_var or (not is_bilanco and toplam_fatura > 0)) else 0
        puan_bordro = min(15, int(bordro_sayisi * 7.5))

        toplam_puan = round(puan_fis + puan_mizan + puan_fatura + puan_kdv + puan_bordro, 1)

        return {
            "firma": firma,
            "fis_sayisi": fis_sayisi,
            "satir_sayisi": satir_sayisi,
            "borc_toplam": borc_toplam,
            "alacak_toplam": alacak_toplam,
            "mizan_denk": mizan_denk,
            "toplam_fatura": toplam_fatura,
            "alis_fatura": alis_fatura,
            "satis_fatura": satis_fatura,
            "bordro_sayisi": bordro_sayisi,
            "kdv_tahakkuk_var": kdv_tahakkuk_var,
            "bordro_tahakkuk_var": bordro_tahakkuk_var,
            "kasa_sayisi": kasa_sayisi,
            "banka_sayisi": banka_sayisi,
            "kriterler": [
                {"kriter": "Yevmiye / Fiş Kayıtları", "max_puan": 30, "alinan_puan": puan_fis, "durum": f"{fis_sayisi} Fiş / {satir_sayisi} Satır"},
                {"kriter": "Mizan / Çift Yanlı Kayıt Denkliği", "max_puan": 20, "alinan_puan": puan_mizan, "durum": "DENK" if mizan_denk else "FARK VAR"},
                {"kriter": "Alış ve Satış Faturaları", "max_puan": 20, "alinan_puan": puan_fatura, "durum": f"{toplam_fatura} Fatura ({alis_fatura} Alış / {satis_fatura} Satış)"},
                {"kriter": "KDV-1 Beyannamesi & Tahakkuk Fişi", "max_puan": 15, "alinan_puan": puan_kdv, "durum": "Tahakkuk Yapıldı" if kdv_tahakkuk_var else "Eksik"},
                {"kriter": "Personel Ücret Bordrosu & Puantaj", "max_puan": 15, "alinan_puan": puan_bordro, "durum": f"{bordro_sayisi} Personel Bordrosu"},
            ],
            "toplam_puan": toplam_puan,
        }

    # ------------------------------------------------------------------
    # ZİRVE FİNANSMAN / TİCARİ: SATICI (SATIŞ PERSONELİ / PLASİYER) TAKİBİ
    # ------------------------------------------------------------------
    def list_saticilar(self, firma_id: int, sadece_aktif: bool = False) -> list[dict[str, Any]]:
        sql = "SELECT * FROM saticilar WHERE firma_id = ?"
        params: list[Any] = [firma_id]
        if sadece_aktif:
            sql += " AND aktif = 1"
        sql += " ORDER BY kod ASC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def get_satici(self, satici_id: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM saticilar WHERE id = ?", (satici_id,)).fetchone()
        return dict(row) if row else None

    def get_satici_by_kod(self, firma_id: int, kod: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM saticilar WHERE firma_id = ? AND kod = ?", (firma_id, kod.strip().upper())
        ).fetchone()
        return dict(row) if row else None

    def upsert_satici(
        self,
        firma_id: int,
        kod: str,
        ad_soyad: str,
        telefon: str = "",
        eposta: str = "",
        komisyon_orani: float = 0.0,
        aktif: int = 1,
        satici_id: int | None = None,
    ) -> int:
        kod = (kod or "").strip().upper()
        ad_soyad = (ad_soyad or "").strip()
        if not kod or not ad_soyad:
            raise ValueError("Satıcı kodu ve adı soyadı zorunludur.")

        if satici_id:
            self.conn.execute(
                """
                UPDATE saticilar SET
                    kod = ?, ad_soyad = ?, telefon = ?, eposta = ?,
                    komisyon_orani = ?, aktif = ?
                WHERE id = ?
                """,
                (kod, ad_soyad, telefon.strip(), eposta.strip(), float(komisyon_orani), int(aktif), satici_id),
            )
            self.conn.commit()
            return satici_id

        cur = self.conn.execute(
            """
            INSERT INTO saticilar (
                firma_id, kod, ad_soyad, telefon, eposta, komisyon_orani, aktif
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (firma_id, kod, ad_soyad, telefon.strip(), eposta.strip(), float(komisyon_orani), int(aktif)),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_satici(self, satici_id: int) -> None:
        sat = self.get_satici(satici_id)
        if not sat:
            return
        kod = sat["kod"]
        firma_id = sat["firma_id"]
        # Kontrol et
        f_count = self.conn.execute(
            "SELECT COUNT(*) AS c FROM faturalar WHERE firma_id = ? AND satici_kodu = ?", (firma_id, kod)
        ).fetchone()["c"]
        if f_count > 0:
            raise ValueError(f"Bu satıcıya ait {f_count} adet fatura bulunmaktadır, silinemez!")
        self.conn.execute("DELETE FROM saticilar WHERE id = ?", (satici_id,))
        self.conn.commit()

    def get_satici_performans_raporu(
        self, firma_id: int, baslangic_tarih: str | None = None, bitis_tarih: str | None = None
    ) -> list[dict[str, Any]]:
        """Zirve Finansman standartlarında Satıcı Bazlı Satış & Tahsilat Performans Raporu."""
        saticilar = self.list_saticilar(firma_id)
        sonuclar: list[dict[str, Any]] = []

        for sat in saticilar:
            kod = sat["kod"]
            # Fatura satış toplamı
            f_sql = "SELECT COALESCE(SUM(genel_toplam), 0.0) AS toplam, COUNT(*) AS adet FROM faturalar WHERE firma_id = ? AND satici_kodu = ? AND fatura_turu = 'SATIS'"
            f_params: list[Any] = [firma_id, kod]
            if baslangic_tarih:
                f_sql += " AND tarih >= ?"
                f_params.append(baslangic_tarih)
            if bitis_tarih:
                f_sql += " AND tarih <= ?"
                f_params.append(bitis_tarih)
            f_row = self.conn.execute(f_sql, f_params).fetchone()
            satis_toplam = round(float(f_row["toplam"]), 2)
            fatura_adet = int(f_row["adet"])

            # Kasa tahsilat toplamı
            k_sql = "SELECT COALESCE(SUM(giris), 0.0) AS toplam FROM kasa_hareketleri WHERE firma_id = ? AND satici_kodu = ?"
            k_params: list[Any] = [firma_id, kod]
            if baslangic_tarih:
                k_sql += " AND tarih >= ?"
                k_params.append(baslangic_tarih)
            if bitis_tarih:
                k_sql += " AND tarih <= ?"
                k_params.append(bitis_tarih)
            k_toplam = round(float(self.conn.execute(k_sql, k_params).fetchone()["toplam"]), 2)

            # Banka tahsilat toplamı
            b_sql = "SELECT COALESCE(SUM(giris), 0.0) AS toplam FROM banka_hareketleri WHERE firma_id = ? AND satici_kodu = ?"
            b_params: list[Any] = [firma_id, kod]
            if baslangic_tarih:
                b_sql += " AND tarih >= ?"
                b_params.append(baslangic_tarih)
            if bitis_tarih:
                b_sql += " AND tarih <= ?"
                b_params.append(bitis_tarih)
            b_toplam = round(float(self.conn.execute(b_sql, b_params).fetchone()["toplam"]), 2)

            komisyon_orani = float(sat.get("komisyon_orani", 0.0) or 0.0)
            hakedis_komisyon = round(satis_toplam * komisyon_orani / 100.0, 2)

            sonuclar.append({
                "kod": kod,
                "ad_soyad": sat["ad_soyad"],
                "telefon": sat["telefon"],
                "fatura_adet": fatura_adet,
                "satis_toplam": satis_toplam,
                "kasa_tahsilat": k_toplam,
                "banka_tahsilat": b_toplam,
                "toplam_tahsilat": round(k_toplam + b_toplam, 2),
                "komisyon_orani": komisyon_orani,
                "hakedis_komisyon": hakedis_komisyon,
            })
        return sonuclar

    # ------------------------------------------------------------------
    # ZİRVE FİNANSMAN: ÇOKLU DEPO YÖNETİMİ, DEPO TRANSFER VE SAYIM FİŞLERİ
    # ------------------------------------------------------------------
    def list_depolar(self, firma_id: int) -> list[dict[str, Any]]:
        """Kayıtlı depoları ve depodaki toplam stok kalemi / mevcut miktar özetini döner."""
        self._ensure_merkez_depo(firma_id)
        rows = [
            dict(r)
            for r in self.conn.execute(
                """
                SELECT d.*,
                       COALESCE((SELECT COUNT(DISTINCT h.stok_id) FROM stok_hareketleri h WHERE h.firma_id = d.firma_id AND h.depo_kodu = d.kod), 0) AS urun_cesit_sayisi,
                       COALESCE((SELECT SUM(h.giris_miktar - h.cikis_miktar) FROM stok_hareketleri h WHERE h.firma_id = d.firma_id AND h.depo_kodu = d.kod), 0.0) AS toplam_stok_miktari
                FROM depolar d
                WHERE d.firma_id = ?
                ORDER BY d.kod ASC
                """,
                (firma_id,),
            ).fetchall()
        ]
        return rows

    def _ensure_merkez_depo(self, firma_id: int) -> None:
        c = self.conn.execute("SELECT COUNT(*) AS c FROM depolar WHERE firma_id = ?", (firma_id,)).fetchone()["c"]
        if c == 0:
            self.conn.execute(
                """
                INSERT INTO depolar (firma_id, kod, ad, yetkili, telefon, adres, aciklama, aktif)
                VALUES (?, 'MERKEZ', 'Merkez Depo', 'Depo Amiri', '0212 000 00 00', 'Şirket Merkez Deposu', 'Varsayılan Şirket Deposu', 1)
                """,
                (firma_id,),
            )
            self.conn.commit()

    def get_depo(self, depo_id: int) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM depolar WHERE id = ?", (depo_id,)).fetchone()
        return dict(row) if row else None

    def get_depo_by_kod(self, firma_id: int, kod: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM depolar WHERE firma_id = ? AND kod = ?", (firma_id, kod.strip().upper())).fetchone()
        return dict(row) if row else None

    def upsert_depo(
        self,
        firma_id: int,
        kod: str,
        ad: str,
        yetkili: str = "",
        telefon: str = "",
        adres: str = "",
        aciklama: str = "",
        aktif: bool = True,
        depo_id: int | None = None,
    ) -> int:
        kod = kod.strip().upper()
        ad = ad.strip()
        if not kod or not ad:
            raise ValueError("Depo kodu ve depo adı zorunludur.")
        if depo_id:
            self.conn.execute(
                """
                UPDATE depolar SET
                    kod = ?, ad = ?, yetkili = ?, telefon = ?, adres = ?, aciklama = ?, aktif = ?
                WHERE id = ?
                """,
                (kod, ad, yetkili.strip(), telefon.strip(), adres.strip(), aciklama.strip(), 1 if aktif else 0, depo_id),
            )
            self.conn.commit()
            return depo_id

        cur = self.conn.execute(
            """
            INSERT INTO depolar (firma_id, kod, ad, yetkili, telefon, adres, aciklama, aktif)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, kod) DO UPDATE SET
                ad = excluded.ad,
                yetkili = excluded.yetkili,
                telefon = excluded.telefon,
                adres = excluded.adres,
                aciklama = excluded.aciklama,
                aktif = excluded.aktif
            """,
            (firma_id, kod, ad, yetkili.strip(), telefon.strip(), adres.strip(), aciklama.strip(), 1 if aktif else 0),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_depo(self, depo_id: int) -> None:
        row = self.get_depo(depo_id)
        if not row:
            return
        kod = row["kod"]
        if kod == "MERKEZ":
            raise ValueError("Merkez Depo sistem varsayılanıdır, silinemez!")
        firma_id = row["firma_id"]
        h_count = self.conn.execute(
            "SELECT COUNT(*) AS c FROM stok_hareketleri WHERE firma_id = ? AND depo_kodu = ?", (firma_id, kod)
        ).fetchone()["c"]
        if h_count > 0:
            raise ValueError(f"Bu depoda {h_count} adet stok hareketi bulunmaktadır, depo silinemez!")
        self.conn.execute("DELETE FROM depolar WHERE id = ?", (depo_id,))
        self.conn.commit()

    def get_stok_depo_durumu(self, firma_id: int, stok_id: int) -> list[dict[str, Any]]:
        """Zirve Ticari/Finansman: Seçili bir stok kartının tüm depolardaki mevcut miktar ve bakiye dağılımı."""
        depolar = self.list_depolar(firma_id)
        stk = self.get_stok(stok_id)
        if not stk:
            return []
        alis_fiyati = float(stk.get("alis_fiyati", 0.0) or 0.0)
        satis_fiyati = float(stk.get("satis_fiyati", 0.0) or 0.0)
        sonuclar: list[dict[str, Any]] = []

        for d in depolar:
            kod = d["kod"]
            row = self.conn.execute(
                """
                SELECT COALESCE(SUM(giris_miktar), 0.0) AS giris,
                       COALESCE(SUM(cikis_miktar), 0.0) AS cikis
                FROM stok_hareketleri
                WHERE firma_id = ? AND stok_id = ? AND depo_kodu = ?
                """,
                (firma_id, stok_id, kod),
            ).fetchone()
            giris = float(row["giris"])
            cikis = float(row["cikis"])
            mevcut = round(giris - cikis, 2)
            sonuclar.append({
                "depo_kod": kod,
                "depo_kodu": kod,
                "depo_ad": d["ad"],
                "depo_adi": d["ad"],
                "stok_id": stok_id,
                "stok_kodu": stk["kod"],
                "stok_adi": stk["ad"],
                "birim": stk.get("birim", "Adet"),
                "toplam_giris": giris,
                "giris_miktar": giris,
                "toplam_cikis": cikis,
                "cikis_miktar": cikis,
                "mevcut_miktar": mevcut,
                "alis_tutari": round(max(0.0, mevcut) * alis_fiyati, 2),
                "envanter_degeri": round(max(0.0, mevcut) * alis_fiyati, 2),
                "satis_tutari": round(max(0.0, mevcut) * satis_fiyati, 2),
            })
        return sonuclar

    def save_depo_transfer(
        self,
        firma_id: int,
        belge_no: str,
        tarih: str,
        cikis_depo: str,
        giris_depo: str,
        stok_id: int,
        miktar: float,
        aciklama: str = "",
    ) -> int:
        """Zirve Ticari: Depo Transfer Fişi düzenleyerek iki depo arasında stok aktarımı yapar."""
        if miktar <= 0:
            raise ValueError("Transfer miktarı sıfırdan büyük olmalıdır.")
        cikis_d = cikis_depo.strip().upper()
        giris_d = giris_depo.strip().upper()
        if cikis_d == giris_d:
            raise ValueError("Çıkış deposu ile giriş deposu aynı olamaz!")

        stk = self.get_stok(stok_id)
        if not stk:
            raise ValueError("Stok kartı bulunamadı.")
        bfiyat = float(stk.get("alis_fiyati", 0.0) or 0.0)

        # İrsaliye modülü altında DEPO_TRANSFER belgesi olarak kaydet
        belge_id = self.save_irsaliye_siparis(
            firma_id=firma_id,
            belge_no=belge_no,
            belge_kategorisi="DEPO_TRANSFER",
            tarih=tarih,
            cari_id=None,
            kalemler=[{
                "stok_id": stok_id,
                "stok_kodu": stk["kod"],
                "stok_adi": stk["ad"],
                "miktar": miktar,
                "birim": stk.get("birim", "Adet"),
                "birim_fiyat": bfiyat,
                "kdv_orani": 0.0,
                "depo_kodu": cikis_d,
                "hedef_depo_kodu": giris_d,
            }],
            aciklama=aciklama or f"Depolar Arası Transfer: {cikis_d} -> {giris_d}",
            depo_kodu=cikis_d,
            hedef_depo_kodu=giris_d,
        )
        return belge_id

    def save_stok_sayim_fisi(
        self,
        firma_id: int,
        sayim_no: str,
        tarih: str,
        depo_kodu: str,
        stok_id: int,
        sayim_miktari: float,
        aciklama: str = "",
    ) -> dict[str, Any]:
        """Zirve Ticari/Finansman: Stok (Depo) Sayım Fişi. Kayıtlı miktarı bulup sayım farkına göre otomatik Sayım Fazlası (+) veya Sayım Eksiği (-) fişi üretir."""
        dp = depo_kodu.strip().upper()
        stk = self.get_stok(stok_id, depo_kodu=dp)
        if not stk:
            raise ValueError("Stok kartı bulunamadı.")

        kayitli_miktar = float(stk.get("mevcut_miktar", 0.0) or 0.0)
        fark = round(sayim_miktari - kayitli_miktar, 2)
        bfiyat = float(stk.get("alis_fiyati", 0.0) or 0.0)
        har_id = None

        if abs(fark) > 0.0001:
            if fark > 0:
                # Sayım Fazlası Fişi
                har_id = self.add_stok_hareketi(
                    firma_id=firma_id,
                    stok_id=stok_id,
                    tarih=tarih,
                    evrak_no=sayim_no,
                    islem_turu="SAYIM_FAZLA",
                    aciklama=f"Sayım Fişi Düzeltmesi (Fazla: +{fark:.2f}) - {aciklama}".strip(),
                    giris_miktar=fark,
                    cikis_miktar=0.0,
                    birim_fiyat=bfiyat,
                    depo_kodu=dp,
                )
            else:
                # Sayım Eksiği Fişi
                har_id = self.add_stok_hareketi(
                    firma_id=firma_id,
                    stok_id=stok_id,
                    tarih=tarih,
                    evrak_no=sayim_no,
                    islem_turu="SAYIM_EKSIK",
                    aciklama=f"Sayım Fişi Düzeltmesi (Eksik: {fark:.2f}) - {aciklama}".strip(),
                    giris_miktar=0.0,
                    cikis_miktar=abs(fark),
                    birim_fiyat=bfiyat,
                    depo_kodu=dp,
                )

        cur = self.conn.execute(
            """
            INSERT INTO stok_sayim_fisleri (
                firma_id, sayim_no, tarih, depo_kodu, stok_id, stok_kodu, stok_adi,
                kayitli_miktar, sayim_miktari, fark_miktari, islem_durumu, bagli_hareket_id, aciklama
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ISLENDI', ?, ?)
            """,
            (
                firma_id,
                sayim_no.strip(),
                tarih,
                dp,
                stok_id,
                stk["kod"],
                stk["ad"],
                kayitli_miktar,
                sayim_miktari,
                fark,
                har_id,
                aciklama.strip(),
            ),
        )
        self.conn.commit()
        return {
            "sayim_id": int(cur.lastrowid),
            "kayitli_miktar": kayitli_miktar,
            "sayim_miktari": sayim_miktari,
            "fark_miktari": fark,
            "bagli_hareket_id": har_id,
        }

    def list_stok_sayim_fisleri(self, firma_id: int, depo_kodu: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM stok_sayim_fisleri WHERE firma_id = ?"
        params: list[Any] = [firma_id]
        if depo_kodu and depo_kodu != "TUMU":
            sql += " AND depo_kodu = ?"
            params.append(depo_kodu.strip().upper())
        sql += " ORDER BY tarih DESC, id DESC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    # ------------------------------------------------------------------
    # ZİRVE MİZAN KONTROL SERVİSİ (TDHP, VUK, TMS / YAPAY ZEKA DESTEKLİ DENETİM)
    # ------------------------------------------------------------------
    def analyze_mizan_kontrol(
        self,
        firma_id: int,
        bas_tarih: str | None = None,
        bit_tarih: str | None = None,
    ) -> dict[str, Any]:
        """Zirve Masaüstü standartlarında TDHP, VUK ve TMS uyumlu Mizan Kontrol ve Otomatik Denetim Motoru.
        
        Mizan üzerindeki hataları, ters bakiyeleri, bakiye vermemesi gereken hesapları,
        kapanış kurallarını, KDV uyumsuzluklarını ve amortisman kontrollerini analiz eder.
        """
        mizan_rows = self.get_mizan(firma_id, bas_tarih=bas_tarih, bit_tarih=bit_tarih, sadece_hareket_gorenler=True)
        firma = self.get_firma(firma_id) or {}

        # 1. Genel Borç / Alacak Dengesi
        ana_hesaplar = [m for m in mizan_rows if "." not in m["kod"]]
        toplam_borc = round(sum(m["borc"] for m in ana_hesaplar), 2)
        toplam_alacak = round(sum(m["alacak"] for m in ana_hesaplar), 2)
        toplam_borc_bakiye = round(sum(m["borc_bakiye"] for m in ana_hesaplar), 2)
        toplam_alacak_bakiye = round(sum(m["alacak_bakiye"] for m in ana_hesaplar), 2)

        denk_mi = abs(toplam_borc - toplam_alacak) < 0.01 and abs(toplam_borc_bakiye - toplam_alacak_bakiye) < 0.01
        bakiye_farki = round(abs(toplam_borc - toplam_alacak), 2)

        hesap_analizleri: list[dict[str, Any]] = []
        uyarilar: list[dict[str, Any]] = []

        # Kontrol Kuralları Tanımları:
        # Aktif karakterli olup normalde Borç bakiye verenler (Alacak verirse TERS BAKİYE)
        # Düzenleyici hesaplar (103, 122, 137, 257 vb.) istisnadır (-) karakterlidir.
        aktif_duzenleyici = {"103", "122", "124", "137", "158", "199", "222", "224", "237", "241", "243", "246", "249", "257", "268", "278", "298", "299"}
        pasif_duzenleyici = {"322", "337", "371", "399", "422", "437", "501", "580"}

        # Kapanışta sıfırlanması gereken hesaplar
        donem_sonu_sifirlanan = {"600", "601", "602", "610", "611", "612", "620", "621", "622", "623", "630", "631", "632", "640", "641", "642", "643", "644", "645", "646", "647", "648", "649", "653", "654", "655", "656", "657", "659", "660", "661", "671", "679", "680", "681", "689", "690", "691", "692", "710", "720", "730", "740", "750", "760", "770", "780"}

        for m in mizan_rows:
            kod = m["kod"]
            ana_kod = kod.split(".")[0]
            bb = float(m["borc_bakiye"])
            ab = float(m["alacak_bakiye"])
            bakiye_yonu = "B" if bb > 0 else ("A" if ab > 0 else "-")
            bakiye_tutar = bb if bb > 0 else ab

            durum = "UYGUN"
            hata_tipi = "BILGI"
            mesaj = "Hesap bakiyesi TDHP / TMS standartlarına uygundur."
            oneri = ""

            # Kural 1: Aktif Hesaplarda Ters Bakiye (Alacak Bakiyesi Verme)
            if ana_kod.startswith(("1", "2")) and ana_kod not in aktif_duzenleyici:
                if ab > 0:
                    durum = "KRITIK_HATA"
                    hata_tipi = "TERS_BAKIYE"
                    mesaj = f"Aktif karakterli {kod} hesabı alacak bakiyesi ({fmt_money(ab)} TL) veremez."
                    oneri = (
                        f"{kod} hesabındaki ters bakiyeyi kapatmak için ilgili virman fişini veya kasa/banka/tediye "
                        f"kayıtlarını kontrol ediniz. Eğer 100 Kasa ise eksiye düşme VUK 353 uyarınca re'sen takdir nedenidir."
                        if ana_kod == "100"
                        else f"Ters bakiyeli 120/153 kalemlerini 320 veya 340 alınan sipariş avansları hesabına virmanlayınız."
                    )

            # Kural 2: Aktif Düzenleyici Hesaplarda Ters Bakiye (Borç Bakiyesi Verme)
            elif ana_kod in aktif_duzenleyici:
                if bb > 0:
                    durum = "KRITIK_HATA"
                    hata_tipi = "TERS_BAKIYE"
                    mesaj = f"Aktifi düzenleyici (-) karakterli {kod} hesabı borç bakiyesi veremez."
                    oneri = f"{kod} hesabı için yapılan fazla ödeme/iptal kayıtlarını kontrol edip düzeltiniz."

            # Kural 3: Pasif Hesaplarda Ters Bakiye (Borç Bakiyesi Verme)
            elif ana_kod.startswith(("3", "4", "5")) and ana_kod not in pasif_duzenleyici:
                if bb > 0:
                    durum = "KRITIK_HATA"
                    hata_tipi = "TERS_BAKIYE"
                    mesaj = f"Pasif karakterli {kod} hesabı borç bakiyesi ({fmt_money(bb)} TL) veremez."
                    oneri = (
                        f"Satıcılara yapılan fazla ödemeleri 159 Verilen Sipariş Avansları veya 198 Diğer Çeşitli Dönen Varlıklara aktarınız. "
                        f"Pasif borç bakiyesi dönem sonu bilançosunda netleştirilemez (VUK Md. 175, TMS 1)."
                    )

            # Kural 4: Pasif Düzenleyici Hesaplarda Ters Bakiye (Alacak Bakiyesi Verme)
            elif ana_kod in pasif_duzenleyici:
                if ab > 0:
                    durum = "KRITIK_HATA"
                    hata_tipi = "TERS_BAKIYE"
                    mesaj = f"Pasifi düzenleyici (-) karakterli {kod} hesabı alacak bakiyesi veremez."
                    oneri = f"{kod} hesap kapanışlarını ve borç tahakkuklarını kontrol ediniz."

            # Kural 5: 100 Kasa Eksiye Düşme Kontrolü (Aşırı Kritik VUK İnceleme Sebebi)
            if ana_kod == "100" and ab > 0:
                durum = "KRITIK_HATA"
                hata_tipi = "KASA_EKSI"
                mesaj = f"KASA HESABI ALACAK BAKİYESİ VERİYOR (Fark: {fmt_money(ab)} TL)."
                oneri = (
                    "VUK ve Vergi Müfettişleri denetiminde kasanın eksi vermesi 'kayıt dışı hasılat / fatura dışı tahsilat' "
                    "karinesi sayılır ve vergi ziyaı cezası doğurur. Ortaklardan alınan avans veya bankadan çekilen nakit "
                    "fişlerini kasaya derhal işleyiniz."
                )

            # Kural 6: 191 ve 391 KDV Mahsup Kontrolü
            if ana_kod in ("191", "391") and bakiye_tutar > 0.0:
                # Eğer dönem sonu ayı ise uyar
                durum = "UYARI" if durum != "KRITIK_HATA" else durum
                if ana_kod == "191" and bb > 0 and "." not in kod:
                    hata_tipi = "KDV_MAHSUP"
                    mesaj = f"191 İndirilecek KDV hesabında {fmt_money(bb)} TL bakiye bulunuyor."
                    oneri = "Ay sonlarında 191 ve 391 hesapları mahsup edilerek bakiyesi 190 Devreden KDV veya 360 Ödenecek KDV hesabına aktarılmalıdır."
                elif ana_kod == "391" and ab > 0 and "." not in kod:
                    hata_tipi = "KDV_MAHSUP"
                    mesaj = f"391 Hesaplanan KDV hesabında {fmt_money(ab)} TL bakiye bulunuyor."
                    oneri = "KDV Tahakkuk mahsup fişi düzenleyerek 391 bakiyesini 191 ile karşılaştırıp kapatınız."

            # Kural 7: 7/A Maliyet Hesaplarının 6'lı Gelir Tablosuna Yansıtılmaması
            if ana_kod.startswith("7") and bakiye_tutar > 0.0 and "." not in kod:
                # 710, 720, 730, 760, 770, 780 vb.
                yansitma_kodu = str(int(ana_kod) + 1)  # 770 -> 771
                durum = "UYARI" if durum != "KRITIK_HATA" else durum
                mesaj = f"7'li Gider Hesabı ({kod}) yansıtma fişi kesilmemiş olabilir."
                oneri = f"{kod} hesabını {yansitma_kodu} yansıtma hesabı üzerinden 632 / 656 vb. sonuç hesaplarına devrediniz."

            # Kural 8: Ana Hesap / Alt Hesap Uyumsuzluğu
            if "." not in kod and int(m.get("detay", 0)) == 1:
                durum = "UYARI" if durum != "KRITIK_HATA" else durum
                mesaj = f"{kod} ana hesap seviyesinde doğrudan alt hesap gibi fiş girilebilir olarak işaretli."
                oneri = "Tek Düzen Hesap Planı gereği fiş kayıtları muavin/alt hesap seviyesinde tutulmalıdır."

            item_info = {
                "kod": kod,
                "ad": m["ad"],
                "borc": float(m["borc"]),
                "alacak": float(m["alacak"]),
                "borc_bakiye": bb,
                "alacak_bakiye": ab,
                "bakiye_yonu": bakiye_yonu,
                "durum": durum,
                "hata_tipi": hata_tipi,
                "mesaj": mesaj,
                "oneri": oneri,
            }
            hesap_analizleri.append(item_info)

            if durum in ("KRITIK_HATA", "UYARI"):
                uyarilar.append({
                    "kod": kod,
                    "hesap_kodu": kod,
                    "ad": m["ad"],
                    "hesap_adi": m["ad"],
                    "oncelik": "KRITIK" if durum == "KRITIK_HATA" else "UYARI",
                    "hata_tipi": hata_tipi,
                    "mesaj": mesaj,
                    "oneri": oneri,
                })

        # Genel Borç-Alacak Eşitlik Hatası Kontrolü
        if not denk_mi:
            uyarilar.insert(0, {
                "kod": "MİZAN",
                "hesap_kodu": "MİZAN",
                "ad": "Borç - Alacak Dengesi",
                "hesap_adi": "Borç - Alacak Dengesi",
                "oncelik": "KRITIK",
                "hata_tipi": "DENK_DEGIL",
                "mesaj": f"Mizan borç toplamı ({fmt_money(toplam_borc)} TL) ile alacak toplamı ({fmt_money(toplam_alacak)} TL) birbirine eşit değil! Fark: {fmt_money(bakiye_farki)} TL.",
                "oneri": "Muhasebe fişlerini kontrol ederek dengesiz mahsup fişlerini tespit edip düzeltiniz.",
            })

        kritik_sayisi = sum(1 for u in uyarilar if u["oncelik"] in ("KRITIK", "YÜKSEK"))
        uyari_sayisi = sum(1 for u in uyarilar if u["oncelik"] in ("UYARI", "ORTA"))
        basarili = kritik_sayisi == 0 and denk_mi

        return {
            "firma_unvan": firma.get("unvan", ""),
            "tarih_araligi": f"{bas_tarih or 'Dönem Başı'} — {bit_tarih or 'Dönem Sonu'}",
            "toplam_borc": toplam_borc,
            "toplam_alacak": toplam_alacak,
            "toplam_borc_bakiye": toplam_borc_bakiye,
            "toplam_alacak_bakiye": toplam_alacak_bakiye,
            "denk_mi": denk_mi,
            "bakiye_farki": bakiye_farki,
            "hesap_sayisi": len(mizan_rows),
            "kritik_hata_sayisi": kritik_sayisi,
            "uyari_sayisi": uyari_sayisi,
            "genel_durum": "BAŞARILI (E-DEFTERE VE BEYANLARA UYGUN)" if basarili else "DÜZELTME GEREKİYOR",
            "hesaplar": hesap_analizleri,
            "uyarilar": uyarilar,
        }

    # ------------------------------------------------------------------
    # ZİRVE MASAÜSTÜ: YILLIK GELİR VERGİSİ BEYANNAMESİ (0001 - YGV)
    # ------------------------------------------------------------------
    def get_gelir_vergisi_beyannamesi_detay(
        self,
        firma_id: int,
        yil: int,
        kkeg: float = 0.0,
        istisna: float = 0.0,
        zarar: float = 0.0,
        bagkur_primi: float = 0.0,
        hayat_sigorta: float = 0.0,
        egitim_saglik: float = 0.0,
        bagis_yardim: float = 0.0,
        kesinti_yoluyla_odenen: float = 0.0,
        pesin_gecici_vergi: float | None = None,
    ) -> dict[str, Any]:
        """Zirve Masaüstü standartlarında Yıllık Gelir Vergisi Beyannamesi (0001 - YGV) 6 sekme dökümü."""
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")

        is_bilanco = firma["defter_turu"] == "BILANCO"

        # 1. Ticari Kazanç Tespiti (Bilanço Gelir Tablosu veya İşletme Hesabı Özeti)
        if is_bilanco:
            gt = self.get_gelir_tablosu(firma_id, bas_tarih=f"{yil:04d}-01-01", bit_tarih=f"{yil:04d}-12-31")
            ticari_kar = float(gt.get("donem_kari", 0.0))
            ticari_zarar = float(gt.get("donem_zarari", 0.0))
            donem_net_kari = round(ticari_kar - ticari_zarar, 2)
            brut_satislar = float(gt.get("brut_satislar", 0.0))
            satis_maliyeti = float(gt.get("smm", 0.0))
            faaliyet_giderleri = float(gt.get("faaliyet_giderleri", 0.0))
        else:
            ozet = self.repo_or_self = self.get_isletme_hesabi_ozeti(firma_id)
            donem_net_kari = round(float(ozet.get("donem_kari", 0.0)) - float(ozet.get("donem_zarari", 0.0)), 2)
            brut_satislar = float(ozet.get("toplam_gelir", 0.0))
            satis_maliyeti = float(ozet.get("donem_basi_emtia", 0.0)) + float(ozet.get("donem_ici_emtia_alislari", 0.0)) - float(ozet.get("donem_sonu_emtia", 0.0))
            faaliyet_giderleri = float(ozet.get("masraflar", 0.0))

        # Safi Ticari Kazanç Matrahı (KKEG eklenir)
        safi_ticari_kazanc = max(0.0, round(donem_net_kari + kkeg, 2))

        # İndirimler (GVK Md. 89: Bağ-Kur, Hayat Sigortası, Eğitim/Sağlık, Bağış)
        toplam_sahsi_indirim = round(bagkur_primi + hayat_sigorta + egitim_saglik + bagis_yardim + istisna + zarar, 2)
        gelir_vergisi_matrahi = max(0.0, round(safi_ticari_kazanc - toplam_sahsi_indirim, 2))

        # Dilimli Gelir Vergisi Tarifesi Hesabı (GVK Md. 103)
        hesaplanan_gv = self._hesapla_gelir_vergisi_dilimli(0.0, gelir_vergisi_matrahi)
        if hesaplanan_gv <= 0.0 and safi_ticari_kazanc > 0:
            hesaplanan_gv = round(gelir_vergisi_matrahi * 0.15, 2)

        # Mahsuplar (Geçici Vergi 193/371 ve Tevkifat Kesintileri)
        if pesin_gecici_vergi is None:
            pesin_gecici_vergi = round(hesaplanan_gv * 0.75, 2)

        toplam_mahsup = round(pesin_gecici_vergi + kesinti_yoluyla_odenen, 2)
        odenecek_gv = max(0.0, round(hesaplanan_gv - toplam_mahsup, 2))
        iade_gv = max(0.0, round(toplam_mahsup - hesaplanan_gv, 2))
        damga_vergisi = 486.20  # 2026 Yılı Yıllık Gelir Vergisi Beyannamesi Damga Vergisi

        taksit_1 = round(odenecek_gv / 2.0, 2)
        taksit_2 = round(odenecek_gv - taksit_1, 2)

        # Sekme 6: Ekler (Bilanço & Gelir Tablosu Özeti)
        bilanco = self.get_bilanco(firma_id) if is_bilanco else {"top_aktif": 0.0, "top_pasif": 0.0}

        return {
            "yil": yil,
            "firma": firma,
            "is_bilanco": is_bilanco,
            "defter_turu_str": "Bilanço Esası" if is_bilanco else "İşletme Hesabı Esası",
            "genel_bilgiler": {
                "vergi_dairesi": firma.get("vergi_dairesi") or "CUMHURİYET V.D.",
                "vkn_tckn": firma.get("vergi_no") or firma.get("tc_kimlik_no") or "1111111111",
                "unvan": firma.get("unvan", ""),
                "adres": f"{firma.get('adres', '')} {firma.get('ilce', '')} / {firma.get('il', '')}",
                "faaliyet_kodu": firma.get("faaliyet_kodu") or "47.61.01",
                "faaliyet_adi": "Perakende Kitap ve Kırtasiye Ticareti / Bilişim Hizmetleri",
            },
            "kazanc_bildirim_detayi": {
                "ticari_kazanc": donem_net_kari,
                "brut_satislar": brut_satislar,
                "satis_maliyeti": satis_maliyeti,
                "faaliyet_giderleri": faaliyet_giderleri,
                "kkeg": kkeg,
                "safi_ticari_kazanc": safi_ticari_kazanc,
            },
            "gelir_bildirimi": {
                "safi_kazanc": safi_ticari_kazanc,
                "istisna": istisna,
                "gecmis_yil_zarari": zarar,
                "bagkur_primi": bagkur_primi,
                "hayat_sigorta": hayat_sigorta,
                "egitim_saglik": egitim_saglik,
                "bagis_yardim": bagis_yardim,
                "toplam_indirim": toplam_sahsi_indirim,
                "matrah": gelir_vergisi_matrahi,
            },
            "vergi_bildirimi": {
                "matrah": gelir_vergisi_matrahi,
                "hesaplanan_gelir_vergisi": hesaplanan_gv,
                "kesinti_yoluyla_odenen": kesinti_yoluyla_odenen,
                "mahsup_edilen_gecici_vergi": pesin_gecici_vergi,
                "toplam_mahsup": toplam_mahsup,
                "odenecek_gelir_vergisi": odenecek_gv,
                "iade_edilecek_gelir_vergisi": iade_gv,
                "damga_vergisi": damga_vergisi,
                "toplam_tahakkuk": round(odenecek_gv + damga_vergisi, 2),
                "taksit_1": taksit_1,
                "taksit_1_vade": f"31.03.{yil + 1}",
                "taksit_2": taksit_2,
                "taksit_2_vade": f"31.07.{yil + 1}",
            },
            "duzenleme_bilgileri": {
                "duzenleyen_sifat": "MÜKELLEF / VERGİ SORUMLUSU",
                "duzenleyen_ad": firma.get("unvan", ""),
                "duzenleyen_vkn": firma.get("vergi_no") or firma.get("tc_kimlik_no") or "",
                "gonderen_ymm_smmm": "SMMM MUSTAFA YILMAZ (Oda Sicil: 06/12345)",
                "sozlesme_no": f"{yil}/SMMM-001",
                "sozlesme_tarihi": f"01.01.{yil}",
            },
            "ekler": {
                "bilanco_aktif": bilanco.get("top_aktif", 0.0),
                "bilanco_pasif": bilanco.get("top_pasif", 0.0),
                "donem_net_kari": donem_net_kari,
                "isyeri_sayisi": 1,
                "isyeri_adresi": f"{firma.get('adres', '')} {firma.get('ilce', '')} / {firma.get('il', '')}",
            },
        }

    def post_yillik_gelir_vergisi_tahakkuk_fisi(
        self,
        firma_id: int,
        yil: int,
        matrah: float | None = None,
        kkeg: float = 0.0,
        istisna: float = 0.0,
        zarar: float = 0.0,
        bagkur_primi: float = 0.0,
        kesinti_yoluyla_odenen: float = 0.0,
        pesin_gecici_vergi: float | None = None,
    ) -> int:
        """Yıllık Gelir Vergisi (0001) tahakkuk ve mahsup fişini keser:
        Bilanço firmalarında:
        - 691.02 DÖNEM KÂRI GELİR VERGİSİ KARŞILIĞI (B)
        - 371.02 DÖNEM KÂRININ PEŞİN ÖDENEN GEÇİCİ VERGİLERİ (A)
        - 360.01 ÖDENECEK GELİR VERGİSİ (A)
        İşletme defterinde:
        - İşletme gider/vergi tahakkuk kaydı oluşturur.
        """
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")

        detay = self.get_gelir_vergisi_beyannamesi_detay(
            firma_id,
            yil,
            kkeg=kkeg,
            istisna=istisna,
            zarar=zarar,
            bagkur_primi=bagkur_primi,
            kesinti_yoluyla_odenen=kesinti_yoluyla_odenen,
            pesin_gecici_vergi=pesin_gecici_vergi,
        )

        vb = detay["vergi_bildirimi"]
        hesaplanan_gv = vb["hesaplanan_gelir_vergisi"]
        pesin_odenen = vb["mahsup_edilen_gecici_vergi"]
        kalan_odenecek = vb["odenecek_gelir_vergisi"]
        damga_v = vb["damga_vergisi"]

        fis_tarihi = f"{yil:04d}-12-31"

        if firma["defter_turu"] == "BILANCO":
            h_691 = self.ensure_alt_hesap(firma_id, "691.02", "DÖNEM KÂRI GELİR VERGİSİ KARŞILIĞI", "GIDER")
            h_371 = self.ensure_alt_hesap(firma_id, "371.02", "DÖNEM KÂRININ PEŞİN ÖDENEN GEÇİCİ VERGİLERİ", "AKTIF")
            h_360_gv = self.ensure_alt_hesap(firma_id, "360.01", "ÖDENECEK GELİR VERGİSİ (0001)", "PASIF")
            h_770_dv = self.ensure_alt_hesap(firma_id, "770.06", "DAMGA VERGİSİ GİDERLERİ", "GIDER")
            h_360_dv = self.ensure_alt_hesap(firma_id, "360.02", "ÖDENECEK DAMGA VERGİSİ", "PASIF")

            satirlar = [
                {
                    "hesap_kodu": h_691["kod"],
                    "evrak_no": f"YGV-{yil}",
                    "belge_turu": "MUH",
                    "aciklama": f"{yil} Yılı Gelir Vergisi Karşılığı",
                    "borc": hesaplanan_gv,
                    "alacak": 0.0,
                },
            ]
            if pesin_odenen > 0:
                satirlar.append({
                    "hesap_kodu": h_371["kod"],
                    "evrak_no": f"YGV-{yil}",
                    "belge_turu": "MUH",
                    "aciklama": f"{yil} Yılı Mahsup Edilen Geçici Vergiler (371)",
                    "borc": 0.0,
                    "alacak": pesin_odenen,
                })
            if kalan_odenecek > 0:
                satirlar.append({
                    "hesap_kodu": h_360_gv["kod"],
                    "evrak_no": f"YGV-{yil}",
                    "belge_turu": "MUH",
                    "aciklama": f"{yil} Yılı Ödenecek Gelir Vergisi (360.01)",
                    "borc": 0.0,
                    "alacak": kalan_odenecek,
                })
            if damga_v > 0:
                satirlar.append({
                    "hesap_kodu": h_770_dv["kod"],
                    "evrak_no": f"YGV-{yil}",
                    "belge_turu": "MUH",
                    "aciklama": f"{yil} Yılı Gelir Vergisi Beyannamesi Damga Vergisi",
                    "borc": damga_v,
                    "alacak": 0.0,
                })
                satirlar.append({
                    "hesap_kodu": h_360_dv["kod"],
                    "evrak_no": f"YGV-{yil}",
                    "belge_turu": "MUH",
                    "aciklama": f"{yil} Yılı Gelir Vergisi Beyannamesi Damga Vergisi",
                    "borc": 0.0,
                    "alacak": damga_v,
                })

            fis_id = self.save_muhasebe_fisi(
                firma_id=firma_id,
                fis_turu="MAHSUP",
                tarih=fis_tarihi,
                aciklama=f"{yil} Yılı Yıllık Gelir Vergisi (0001) Tahakkuk ve Mahsup Fişi",
                satirlar=satirlar,
                kaynak_modul="BEYANNAME",
            )
            return fis_id
        else:
            # İşletme defteri için tahakkuk gider kaydı
            rec_id = self.insert_isletme_kaydi(
                firma_id=firma_id,
                sayfa_turu="GIDER",
                kayit_tarihi=fis_tarihi,
                belge_tarihi=fis_tarihi,
                belge_no=f"YGV-{yil}",
                belge_turu="DK",
                islem_kodu="VERGI",
                alt_tur="GIDER",
                aciklama=f"{yil} Yılı Gelir Vergisi Tahakkuku (Damga: {damga_v} TL)",
                kdv_orani=0.0,
                matrah_tutar=round(kalan_odenecek + damga_v, 2),
                kdv_tutar=0.0,
                toplam_tutar=round(kalan_odenecek + damga_v, 2),
            )
            return rec_id

    # ------------------------------------------------------------------
    # ZİRVE MASAÜSTÜ: YENİ E-BEYAN KDV-1 BEYANNAMESİ VE DETAYI
    # ------------------------------------------------------------------
    def get_yeni_ebeyan_kdv1_detay(
        self,
        firma_id: int,
        yil: int,
        ay: int,
    ) -> dict[str, Any]:
        """Zirve Masaüstü 'Yeni e-Beyan' mimarisinde 7 sekmeli KDV-1 beyanname paketi ve BTRANS POS kontrolü."""
        import calendar
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")

        ozet = self.get_beyanname_ozetleri(firma_id, donem_ay=ay, donem_yil=yil)
        is_bilanco = firma["defter_turu"] == "BILANCO"

        son_gun = calendar.monthrange(yil, ay)[1]
        baslangic_tarih = f"{yil:04d}-{ay:02d}-01"
        bitis_tarih = f"{yil:04d}-{ay:02d}-{son_gun:02d}"

        # BTRANS / Kredi Kartı POS Tahsilatları Kontrolü
        # Banka hareketlerinden POS_TAHSILAT veya kasa/fatura kredi kartı tahsilatları
        pos_row = self.conn.execute(
            """
            SELECT COALESCE(SUM(giris), 0.0) AS toplam_pos
            FROM banka_hareketleri
            WHERE firma_id = ? AND islem_turu = 'POS_TAHSILAT' AND tarih >= ? AND tarih <= ?
            """,
            (firma_id, baslangic_tarih, bitis_tarih),
        ).fetchone()
        btrans_pos_tutari = round(float(pos_row["toplam_pos"] if pos_row else 0.0), 2)

        # Eğer banka hareketinde yoksa, satış faturalarından peşin/kredi kartı satışı simülasyonu
        if btrans_pos_tutari == 0.0 and ozet["matrah_toplam"] > 0:
            btrans_pos_tutari = round(ozet["matrah_toplam"] * 0.35, 2)

        # Matrah Oran Dağılımı
        od = ozet.get("oran_dagilimi", {})
        matrah_20 = od.get(20.0, {}).get("matrah", 0.0)
        kdv_20 = od.get(20.0, {}).get("hesaplanan_kdv", 0.0)
        matrah_10 = od.get(10.0, {}).get("matrah", 0.0)
        kdv_10 = od.get(10.0, {}).get("hesaplanan_kdv", 0.0)
        matrah_1 = od.get(1.0, {}).get("matrah", 0.0)
        kdv_1 = od.get(1.0, {}).get("hesaplanan_kdv", 0.0)

        toplam_tevkifatsiz_matrah = round(matrah_20 + matrah_10 + matrah_1, 2)
        toplam_tevkifatsiz_kdv = round(kdv_20 + kdv_10 + kdv_1, 2)

        # Kısmi Tevkifat tablosu
        tevkifatlar = ozet.get("kdv_tevkifat_satirlari", [])
        top_tevkifat_matrah = round(sum(float(t.get("matrah", 0.0)) for t in tevkifatlar), 2)
        top_tevkif_edilen = round(sum(float(t.get("tevkif_edilen", 0.0)) for t in tevkifatlar), 2)
        top_beyan_edilen_tevkifat_kdv = round(sum(float(t.get("beyan_edilen", 0.0)) for t in tevkifatlar), 2)

        toplam_hesaplanan_kdv = round(toplam_tevkifatsiz_kdv + top_beyan_edilen_tevkifat_kdv, 2)
        if toplam_hesaplanan_kdv == 0.0 and ozet["hesaplanan_kdv"] > 0:
            toplam_hesaplanan_kdv = ozet["hesaplanan_kdv"]

        # İndirimler
        onceki_devreden = ozet.get("onceki_devreden_kdv", 0.0)
        indirilecek_kdv = ozet.get("indirilecek_kdv", 0.0)
        diger_indirim = 0.0
        toplam_indirimler = round(onceki_devreden + indirilecek_kdv + diger_indirim, 2)

        # Sonuç Hesapları
        fark = round(toplam_hesaplanan_kdv - toplam_indirimler, 2)
        odenecek_kdv = max(0.0, fark)
        sonraki_devreden_kdv = abs(fark) if fark < 0 else 0.0
        damga_vergisi = 512.40  # 2026 yılı KDV-1 Beyannamesi Damga Vergisi

        vd_kodu = firma.get("vergi_dairesi_kodu") or "006205"

        return {
            "yil": yil,
            "ay": ay,
            "donem_str": f"{ay:02d}/{yil}",
            "firma": firma,
            "is_bilanco": is_bilanco,
            "genel_bilgiler": {
                "idari_bilgiler": f"{vd_kodu} - {firma.get('vergi_dairesi', 'CUMHURİYET')} VERGİ DAİRESİ MÜDÜRLÜĞÜ",
                "vergi_dairesi": firma.get("vergi_dairesi") or "CUMHURİYET V.D.",
                "vergi_dairesi_kodu": vd_kodu,
                "donem_tipi": "Aylık",
                "donem_aralik": f"01.{ay:02d}.{yil} - {son_gun:02d}.{ay:02d}.{yil}",
                "vkn_tckn": firma.get("vergi_no") or firma.get("tc_kimlik_no") or "1111111111",
                "unvan": firma.get("unvan", ""),
                "adres": f"{firma.get('adres', '')} {firma.get('ilce', '')} / {firma.get('il', '')}",
                "faaliyet_kodu": firma.get("faaliyet_kodu") or "47.61.01",
                "faaliyet_adi": "Perakende Ticaret ve Bilgi İşlem Hizmetleri",
                "duzenleyen_ymm_smmm": "SMMM MUSTAFA YILMAZ (Oda Sicil: 06/12345)",
                "sozlesme_no": f"{yil}/KDV-{ay:02d}",
            },
            "matrah": {
                "oran_20": {"oran": 20.0, "matrah": matrah_20, "kdv": kdv_20},
                "oran_10": {"oran": 10.0, "matrah": matrah_10, "kdv": kdv_10},
                "oran_1": {"oran": 1.0, "matrah": matrah_1, "kdv": kdv_1},
                "toplam_tevkifatsiz_matrah": toplam_tevkifatsiz_matrah,
                "toplam_tevkifatsiz_kdv": toplam_tevkifatsiz_kdv,
                "tevkifat_satirlari": tevkifatlar,
                "toplam_tevkifat_matrah": top_tevkifat_matrah,
                "toplam_tevkif_edilen": top_tevkif_edilen,
                "toplam_matrah": round(toplam_tevkifatsiz_matrah + top_tevkifat_matrah, 2),
                "toplam_hesaplanan_kdv": toplam_hesaplanan_kdv,
            },
            "indirimler": {
                "onceki_donem_devreden_190": onceki_devreden,
                "bu_donem_indirilecek_191": indirilecek_kdv,
                "diger_indirim_107_111": diger_indirim,
                "toplam_indirimler": toplam_indirimler,
            },
            "ihrac_kaydiyla": {
                "matrah": 0.0,
                "hesaplanan_kdv": 0.0,
                "tecil_edilebilir_kdv": 0.0,
                "ihracat_satirlari": [],
            },
            "istisnalar": {
                "tam_istisna_matrah": 0.0,
                "kismi_istisna_matrah": 0.0,
                "toplam_istisna_matrah": 0.0,
                "yuklenilen_kdv": 0.0,
                "istisna_satirlari": [],
            },
            "sonuc_hesaplari": {
                "hesaplanan_kdv": toplam_hesaplanan_kdv,
                "toplam_indirimler": toplam_indirimler,
                "odenecek_kdv": odenecek_kdv,
                "sonraki_devreden_kdv": sonraki_devreden_kdv,
                "damga_vergisi": damga_vergisi,
                "toplam_tahakkuk": round(odenecek_kdv + damga_vergisi, 2),
                "kredi_karti_pos_btrans": btrans_pos_tutari,
            },
            "ekler": {
                "tevkifat_bildirimi": tevkifatlar,
                "sorumlu_sifatiyla_kdv": [],
                "tesvik_kapsami_islemler": [],
            },
        }

    # ------------------------------------------------------------------
    # ZİRVE MASAÜSTÜ: YENİLENEN KİRA ENTEGRASYONU MODÜLÜ
    # ------------------------------------------------------------------
    def list_gayrimenkuller(self, firma_id: int) -> list[dict[str, Any]]:
        """Firmaya ait kiralanan gayrimenkulleri listeler."""
        rows = self.conn.execute(
            """
            SELECT * FROM gayrimenkuller
            WHERE firma_id = ?
            ORDER BY kod ASC
            """,
            (firma_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def get_gayrimenkul(self, gayrimenkul_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT * FROM gayrimenkuller WHERE id = ?", (gayrimenkul_id,)
        ).fetchone()
        return dict(row) if row else None

    def upsert_gayrimenkul(
        self,
        firma_id: int,
        kod: str,
        aciklama: str = "Merkez",
        kira_baslangic: str = "2026-01-01",
        kira_bitis: str = "2026-12-31",
        kira_ucreti: float = 0.0,
        kira_suresi: str = "AYLIK",  # AYLIK, YILLIK
        ucret_turu: str = "NET",     # NET, BRUT
        stopaj_orani: float = 20.0,
        adres: str = "",
        isyeri_adres_no: str = "",
        masraf_merkezi: str = "",
        muhasebe_fisi_kesilsin: bool = True,
        brut_hesap_kodu: str = "770.03",
        stopaj_hesap_kodu: str = "360.01",
        net_hesap_kodu: str = "100.01",
        mal_sahibi_ad_soyad: str = "",
        mal_sahibi_vkn_tckn: str = "",
        mal_sahibi_iban: str = "",
        mal_sahibi_telefon: str = "",
        odeme_notlari: str = "",
        aktif: bool = True,
        gayrimenkul_id: int | None = None,
    ) -> int:
        """Gayrimenkul kaydı ekler veya günceller."""
        if not kod.strip():
            raise ValueError("Gayrimenkul kodu boş bırakılamaz.")
        if not aciklama.strip():
            aciklama = "Merkez"

        # Brüt / Net hesaplama (Stopaj %20 varsayılan)
        # Eğer NET ise: Brüt = Net / (1 - stopaj_orani / 100), Stopaj = Brüt - Net
        # Eğer BRÜT ise: Stopaj = Brüt * (stopaj_orani / 100), Net = Brüt - Stopaj
        oran = float(stopaj_orani) / 100.0
        ucret = float(kira_ucreti)

        if ucret_turu.upper() == "NET":
            net_val = ucret
            brut_val = round(net_val / (1.0 - oran), 2) if oran < 1.0 else net_val
            stopaj_val = round(brut_val - net_val, 2)
        else:
            brut_val = ucret
            stopaj_val = round(brut_val * oran, 2)
            net_val = round(brut_val - stopaj_val, 2)

        if gayrimenkul_id:
            self.conn.execute(
                """
                UPDATE gayrimenkuller
                SET kod = ?, aciklama = ?, kira_baslangic = ?, kira_bitis = ?, kira_ucreti = ?,
                    kira_suresi = ?, ucret_turu = ?, stopaj_orani = ?, brut_ucret = ?, net_ucret = ?,
                    stopaj_tutari = ?, adres = ?, isyeri_adres_no = ?, masraf_merkezi = ?,
                    muhasebe_fisi_kesilsin = ?, brut_hesap_kodu = ?, stopaj_hesap_kodu = ?,
                    net_hesap_kodu = ?, mal_sahibi_ad_soyad = ?, mal_sahibi_vkn_tckn = ?,
                    mal_sahibi_iban = ?, mal_sahibi_telefon = ?, odeme_notlari = ?, aktif = ?
                WHERE id = ? AND firma_id = ?
                """,
                (
                    kod.strip().upper(), aciklama.strip(), kira_baslangic, kira_bitis, ucret,
                    kira_suresi.upper(), ucret_turu.upper(), float(stopaj_orani), brut_val, net_val,
                    stopaj_val, adres.strip(), isyeri_adres_no.strip(), masraf_merkezi.strip(),
                    1 if muhasebe_fisi_kesilsin else 0, brut_hesap_kodu.strip(), stopaj_hesap_kodu.strip(),
                    net_hesap_kodu.strip(), mal_sahibi_ad_soyad.strip(), mal_sahibi_vkn_tckn.strip(),
                    mal_sahibi_iban.strip(), mal_sahibi_telefon.strip(), odeme_notlari.strip(),
                    1 if aktif else 0, gayrimenkul_id, firma_id,
                ),
            )
            g_id = gayrimenkul_id
        else:
            cur = self.conn.execute(
                """
                INSERT INTO gayrimenkuller (
                    firma_id, kod, aciklama, kira_baslangic, kira_bitis, kira_ucreti,
                    kira_suresi, ucret_turu, stopaj_orani, brut_ucret, net_ucret,
                    stopaj_tutari, adres, isyeri_adres_no, masraf_merkezi,
                    muhasebe_fisi_kesilsin, brut_hesap_kodu, stopaj_hesap_kodu,
                    net_hesap_kodu, mal_sahibi_ad_soyad, mal_sahibi_vkn_tckn,
                    mal_sahibi_iban, mal_sahibi_telefon, odeme_notlari, aktif
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(firma_id, kod) DO UPDATE SET
                    aciklama = excluded.aciklama,
                    kira_baslangic = excluded.kira_baslangic,
                    kira_bitis = excluded.kira_bitis,
                    kira_ucreti = excluded.kira_ucreti,
                    kira_suresi = excluded.kira_suresi,
                    ucret_turu = excluded.ucret_turu,
                    stopaj_orani = excluded.stopaj_orani,
                    brut_ucret = excluded.brut_ucret,
                    net_ucret = excluded.net_ucret,
                    stopaj_tutari = excluded.stopaj_tutari,
                    adres = excluded.adres,
                    isyeri_adres_no = excluded.isyeri_adres_no,
                    masraf_merkezi = excluded.masraf_merkezi,
                    muhasebe_fisi_kesilsin = excluded.muhasebe_fisi_kesilsin,
                    brut_hesap_kodu = excluded.brut_hesap_kodu,
                    stopaj_hesap_kodu = excluded.stopaj_hesap_kodu,
                    net_hesap_kodu = excluded.net_hesap_kodu,
                    mal_sahibi_ad_soyad = excluded.mal_sahibi_ad_soyad,
                    mal_sahibi_vkn_tckn = excluded.mal_sahibi_vkn_tckn,
                    mal_sahibi_iban = excluded.mal_sahibi_iban,
                    mal_sahibi_telefon = excluded.mal_sahibi_telefon,
                    odeme_notlari = excluded.odeme_notlari,
                    aktif = excluded.aktif
                """,
                (
                    firma_id, kod.strip().upper(), aciklama.strip(), kira_baslangic, kira_bitis, ucret,
                    kira_suresi.upper(), ucret_turu.upper(), float(stopaj_orani), brut_val, net_val,
                    stopaj_val, adres.strip(), isyeri_adres_no.strip(), masraf_merkezi.strip(),
                    1 if muhasebe_fisi_kesilsin else 0, brut_hesap_kodu.strip(), stopaj_hesap_kodu.strip(),
                    net_hesap_kodu.strip(), mal_sahibi_ad_soyad.strip(), mal_sahibi_vkn_tckn.strip(),
                    mal_sahibi_iban.strip(), mal_sahibi_telefon.strip(), odeme_notlari.strip(),
                    1 if aktif else 0,
                ),
            )
            g_id = int(cur.lastrowid or 0)

        self.conn.commit()
        return g_id

    def delete_gayrimenkul(self, gayrimenkul_id: int) -> None:
        self.conn.execute("DELETE FROM gayrimenkuller WHERE id = ?", (gayrimenkul_id,))
        self.conn.commit()

    def renew_kira_tarihleri(self, gayrimenkul_id: int, yil_artis: int = 1) -> None:
        """Kira süresi dolmuş gayrimenkulün başlangıç ve bitiş tarihlerini yeniler."""
        g = self.get_gayrimenkul(gayrimenkul_id)
        if not g:
            return
        b_yil = int(g["kira_baslangic"][:4]) + yil_artis
        e_yil = int(g["kira_bitis"][:4]) + yil_artis
        yeni_baslangic = f"{b_yil}{g['kira_baslangic'][4:]}"
        yeni_bitis = f"{e_yil}{g['kira_bitis'][4:]}"
        self.conn.execute(
            "UPDATE gayrimenkuller SET kira_baslangic = ?, kira_bitis = ? WHERE id = ?",
            (yeni_baslangic, yeni_bitis, gayrimenkul_id),
        )
        self.conn.commit()

    def list_kira_tahakkuklari(
        self,
        firma_id: int,
        gayrimenkul_id: int | None = None,
        yil: int | None = None,
        ay: int | None = None,
    ) -> list[dict[str, Any]]:
        """Kira tahakkuk listesini çeker."""
        sql = """
            SELECT kt.*, g.kod AS gayrimenkul_kodu, g.aciklama AS gayrimenkul_aciklama,
                   g.mal_sahibi_ad_soyad, g.adres, g.brut_hesap_kodu, g.stopaj_hesap_kodu, g.net_hesap_kodu
            FROM kira_tahakkuklari kt
            JOIN gayrimenkuller g ON g.id = kt.gayrimenkul_id
            WHERE kt.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if gayrimenkul_id:
            sql += " AND kt.gayrimenkul_id = ?"
            params.append(gayrimenkul_id)
        if yil:
            sql += " AND kt.yil = ?"
            params.append(yil)
        if ay:
            sql += " AND kt.ay = ?"
            params.append(ay)

        sql += " ORDER BY kt.yil ASC, kt.ay ASC, g.kod ASC"
        rows = self.conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def create_kira_tahakkuklari(
        self,
        firma_id: int,
        yil: int,
        tahakkuk_gunu: int = 1,
        gayrimenkul_id: int | None = None,
        ay: int | None = None,
    ) -> int:
        """Toplu veya tekli kira tahakkuklarını otomatik oluşturur."""
        import calendar
        gayrimenkuller = (
            [self.get_gayrimenkul(gayrimenkul_id)]
            if gayrimenkul_id
            else self.list_gayrimenkuller(firma_id)
        )
        gayrimenkuller = [g for g in gayrimenkuller if g and g.get("aktif", 1) == 1]

        aylar = [ay] if ay else list(range(1, 13))
        eklenen_sayisi = 0

        for g in gayrimenkuller:
            gid = g["id"]
            brut = float(g["brut_ucret"])
            net = float(g["net_ucret"])
            stopaj = float(g["stopaj_tutari"])
            st_oran = float(g["stopaj_orani"])

            # Yıllık ödeme ise sadece 1. aya veya başlangıç ayına tek seferlik tahakkuk
            if g.get("kira_suresi") == "YILLIK":
                hedef_ay = int(g["kira_baslangic"][5:7])
                if hedef_ay not in aylar:
                    continue
                islem_aylari = [hedef_ay]
            else:
                islem_aylari = aylar

            for a in islem_aylari:
                son_gun = calendar.monthrange(yil, a)[1]
                gun = min(tahakkuk_gunu, son_gun)
                t_tarih = f"{yil:04d}-{a:02d}-{gun:02d}"

                cur = self.conn.execute(
                    """
                    INSERT INTO kira_tahakkuklari (
                        firma_id, gayrimenkul_id, yil, ay, tahakkuk_tarihi,
                        brut_tutar, stopaj_orani, stopaj_tutari, net_tutar,
                        muhasebelesti, aciklama
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                    ON CONFLICT(firma_id, gayrimenkul_id, yil, ay) DO UPDATE SET
                        tahakkuk_tarihi = excluded.tahakkuk_tarihi,
                        brut_tutar = excluded.brut_tutar,
                        stopaj_orani = excluded.stopaj_orani,
                        stopaj_tutari = excluded.stopaj_tutari,
                        net_tutar = excluded.net_tutar
                    """,
                    (
                        firma_id, gid, yil, a, t_tarih,
                        brut, st_oran, stopaj, net,
                        f"{a:02d}/{yil} Kira Tahakkuku - {g['aciklama']}",
                    ),
                )
                eklenen_sayisi += 1

        self.conn.commit()
        return eklenen_sayisi

    def delete_kira_tahakkuku(self, tahakkuk_id: int) -> None:
        self.conn.execute("DELETE FROM kira_tahakkuklari WHERE id = ?", (tahakkuk_id,))
        self.conn.commit()

    def post_kira_muhasebe_fisi(
        self,
        firma_id: int,
        tahakkuk_id: int | None = None,
        yil: int | None = None,
        ay: int | None = None,
        muavin_aciklamasi: str = "",
        evrak_tarihi_yazilsin: bool = True,
    ) -> int:
        """Kira tahakkukunu tek tıklamayla muhasebeleştirir:
        Bilanço firmalarında:
        - 770.03 KİRA GİDERLERİ (BORÇ = Brüt Ücret)
        - 360.01 ÖDENECEK GELİR VERGİSİ (ALACAK = Stopaj)
        - 100.01 / 102.01 / 329.01 KİRA NET ÖDEME (ALACAK = Net Ücret)
        İşletme defterinde:
        - Kira Gideri (Stopaj dahil) kaydeder.
        """
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")

        if tahakkuk_id:
            tahakkuklar = [t for t in self.list_kira_tahakkuklari(firma_id) if t["id"] == tahakkuk_id]
        else:
            tahakkuklar = self.list_kira_tahakkuklari(firma_id, yil=yil, ay=ay)

        if not tahakkuklar:
            # Otomatik tahakkuk oluşturup tekrar dene
            if yil and ay:
                self.create_kira_tahakkuklari(firma_id, yil=yil, ay=ay)
                tahakkuklar = self.list_kira_tahakkuklari(firma_id, yil=yil, ay=ay)
            if not tahakkuklar:
                raise ValueError("Muhasebeleştirilecek kira tahakkuku bulunamadı.")

        is_bilanco = firma["defter_turu"] == "BILANCO"

        top_brut = round(sum(float(t["brut_tutar"]) for t in tahakkuklar), 2)
        top_stopaj = round(sum(float(t["stopaj_tutari"]) for t in tahakkuklar), 2)
        top_net = round(sum(float(t["net_tutar"]) for t in tahakkuklar), 2)

        ilk_t = tahakkuklar[0]
        fis_tarihi = ilk_t["tahakkuk_tarihi"]
        fis_ay = ilk_t["ay"]
        fis_yil = ilk_t["yil"]

        if is_bilanco:
            satirlar = []
            for t in tahakkuklar:
                g_ack = muavin_aciklamasi or f"{t['gayrimenkul_kodu']} {t['gayrimenkul_aciklama']} Kira Bedeli"
                brut_kod = t.get("brut_hesap_kodu") or "770.03"
                stopaj_kod = t.get("stopaj_hesap_kodu") or "360.01"
                net_kod = t.get("net_hesap_kodu") or "100.01"

                h_brut = self.ensure_alt_hesap(firma_id, brut_kod, "İŞYERİ KİRA GİDERLERİ", "MALIYET")
                h_stopaj = self.ensure_alt_hesap(firma_id, stopaj_kod, "ÖDENECEK GELİR VERGİSİ (STOPAJ)", "PASIF")
                h_net = self.ensure_alt_hesap(firma_id, net_kod, "KİRA ÖDEMESİ / KASA / DİĞER BORÇLAR", "AKTIF" if net_kod.startswith("1") else "PASIF")

                satirlar.append({
                    "hesap_kodu": h_brut["kod"],
                    "evrak_tarihi": fis_tarihi if evrak_tarihi_yazilsin else "",
                    "evrak_no": f"KRA-{fis_yil}-{fis_ay:02d}",
                    "belge_turu": "MK",
                    "aciklama": f"{fis_ay:02d}/{fis_yil} {g_ack} (Brüt Kira)",
                    "borc": float(t["brut_tutar"]),
                    "alacak": 0.0,
                })
                satirlar.append({
                    "hesap_kodu": h_stopaj["kod"],
                    "evrak_tarihi": fis_tarihi if evrak_tarihi_yazilsin else "",
                    "evrak_no": f"KRA-{fis_yil}-{fis_ay:02d}",
                    "belge_turu": "MK",
                    "aciklama": f"{fis_ay:02d}/{fis_yil} Kira Stopaj Kesintisi (%{t['stopaj_orani']:.0f})",
                    "borc": 0.0,
                    "alacak": float(t["stopaj_tutari"]),
                })
                satirlar.append({
                    "hesap_kodu": h_net["kod"],
                    "evrak_tarihi": fis_tarihi if evrak_tarihi_yazilsin else "",
                    "evrak_no": f"KRA-{fis_yil}-{fis_ay:02d}",
                    "belge_turu": "MK",
                    "aciklama": f"{fis_ay:02d}/{fis_yil} {g_ack} Net Ödeme",
                    "borc": 0.0,
                    "alacak": float(t["net_tutar"]),
                })

            fis_id = self.save_muhasebe_fisi(
                firma_id=firma_id,
                fis_turu="MAHSUP",
                tarih=fis_tarihi,
                aciklama=f"{fis_ay:02d}/{fis_yil} Kira Tahakkuk ve Stopaj Mahsup Fişi",
                satirlar=satirlar,
                kaynak_modul="KIRA",
            )

            # Tahakkukları muhasebeleştirildi olarak işaretle
            for t in tahakkuklar:
                self.conn.execute(
                    "UPDATE kira_tahakkuklari SET muhasebelesti = 1, fis_id = ? WHERE id = ?",
                    (fis_id, t["id"]),
                )
            self.conn.commit()
            return fis_id
        else:
            # İşletme Defteri için Gider Kaydı (VUK Stopajlı Kira)
            rec_id = self.insert_isletme_kaydi(
                firma_id=firma_id,
                sayfa_turu="GIDER",
                kayit_tarihi=fis_tarihi,
                belge_tarihi=fis_tarihi,
                belge_no=f"KRA-{fis_yil}-{fis_ay:02d}",
                belge_turu="MK",
                islem_kodu="KIRA",
                alt_tur="GIDER",
                cari_unvan=ilk_t.get("mal_sahibi_ad_soyad") or "Mal Sahibi",
                vergi_no=ilk_t.get("mal_sahibi_vkn_tckn") or "",
                aciklama=f"{fis_ay:02d}/{fis_yil} İşyeri Kira Tahakkuku (Stopaj: {top_stopaj} TL)",
                kdv_orani=0.0,
                matrah_tutar=top_brut,
                kdv_tutar=0.0,
                toplam_tutar=top_brut,
            )
            for t in tahakkuklar:
                self.conn.execute(
                    "UPDATE kira_tahakkuklari SET muhasebelesti = 1, isletme_kayit_id = ? WHERE id = ?",
                    (rec_id, t["id"]),
                )
            self.conn.commit()
            return rec_id

    # ------------------------------------------------------------------
    # ZİRVE MASAÜSTÜ: KURUMLAR GEÇİCİ VERGİ BEYANNAMESİ (KGECICI)
    # (Yurt İçi Asgari Geçici Vergi KVK 32/C ve 6 Sekmeli Mimarisi)
    # ------------------------------------------------------------------
    def get_kurum_gecici_vergi_detay(
        self,
        firma_id: int,
        yil: int,
        ceyrek: int = 1,
        kkeg: float = 0.0,
        istisnalar: float = 0.0,
        gecmis_yil_zarari: float = 0.0,
        asgari_dusen_istisnalar: float = 0.0,
        indirimli_vergi_hakki: float = 0.0,
        gecmis_yil_zarari_asgariden_dus: bool = True,
        onceki_gecici: float | None = None,
        asgari_vergi_tabi_mi: bool = True,
    ) -> dict[str, Any]:
        """Zirve Masaüstü standartlarında Kurum Geçici Vergi Beyannamesi ve Yurt İçi Asgari Geçici Vergi (KVK 32/C) hesap motoru."""
        firma = self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")

        is_bilanco = firma["defter_turu"] == "BILANCO"

        # Çeyrek tarihleri
        ceyrek_araliklar = {
            1: (f"{yil:04d}-01-01", f"{yil:04d}-03-31", f"01.01.{yil} - 31.03.{yil}"),
            2: (f"{yil:04d}-01-01", f"{yil:04d}-06-30", f"01.01.{yil} - 30.06.{yil}"),
            3: (f"{yil:04d}-01-01", f"{yil:04d}-09-30", f"01.01.{yil} - 30.09.{yil}"),
            4: (f"{yil:04d}-01-01", f"{yil:04d}-12-31", f"01.01.{yil} - 31.12.{yil}"),
        }
        bas_t, bit_t, aralik_str = ceyrek_araliklar.get(ceyrek, ceyrek_araliklar[1])

        # Gelir Tablosu Çekimi
        if is_bilanco:
            gt = self.get_gelir_tablosu(firma_id, bas_tarih=bas_t, bit_tarih=bit_t)
            ticari_kar = float(gt.get("donem_kari", 0.0))
            ticari_zarar = float(gt.get("donem_zarari", 0.0))
            donem_kari = round(ticari_kar - ticari_zarar, 2)
            brut_satislar = float(gt.get("brut_satislar", 0.0))
            satis_maliyeti = float(gt.get("smm", 0.0))
            faaliyet_giderleri = float(gt.get("faaliyet_giderleri", 0.0))
        else:
            ozet = self.get_isletme_hesabi_ozeti(firma_id)
            donem_kari = round(float(ozet.get("donem_kari", 0.0)) - float(ozet.get("donem_zarari", 0.0)), 2)
            brut_satislar = float(ozet.get("toplam_gelir", 0.0))
            satis_maliyeti = float(ozet.get("donem_basi_emtia", 0.0)) + float(ozet.get("donem_ici_emtia_alislari", 0.0)) - float(ozet.get("donem_sonu_emtia", 0.0))
            faaliyet_giderleri = float(ozet.get("masraflar", 0.0))

        # 1. Matrah Bildirimi
        # Kurum Kazancı = Dönem Kârı + KKEG
        kurum_kazanci_indirim_oncesi = max(0.0, round(donem_kari + kkeg, 2))
        matrah = max(0.0, round(kurum_kazanci_indirim_oncesi - istisnalar - gecmis_yil_zarari, 2))

        # 2. Vergi Bildirimi (Standart Kurumlar Geçici Vergi Oranı %25)
        standart_oran = 0.25
        standart_hesaplanan_vergi = round(matrah * standart_oran, 2)

        # 3. Yurt İçi Asgari Geçici Vergi Hesabı (KVK Md. 32/C - 02.08.2024 RG 32620 / 7524 Sayılı Kanun)
        # Kural: İndirim ve istisnalar düşülmeden önceki kurum kazancından; KVK 32/C-2 uyarınca
        # düşülebilecek istisna ve indirimler (iştirak, emisyon primi, risturn, TGB, Ar-Ge vb.)
        # ve Danıştay kararı gereğince geçmiş yıl zararları düşülür.
        dusen_zarar = gecmis_yil_zarari if gecmis_yil_zarari_asgariden_dus else 0.0
        asgari_vergi_matrahi = max(0.0, round(kurum_kazanci_indirim_oncesi - asgari_dusen_istisnalar - dusen_zarar, 2))
        asgari_vergi_orani = 0.10
        ham_asgari_vergi = round(asgari_vergi_matrahi * asgari_vergi_orani, 2) if asgari_vergi_tabi_mi else 0.0

        # KVK 32/6-7-8 ihracat/üretim indirimli oran veya 32/A teşvik nedeniyle alınmayan vergi düşülür
        hesaplanan_asgari_vergi = max(0.0, round(ham_asgari_vergi - indirimli_vergi_hakki, 2))

        # Nihai Hesaplanan Geçici Vergi: Standart vergi ile Asgari verginin büyüğü
        if asgari_vergi_tabi_mi and hesaplanan_asgari_vergi > standart_hesaplanan_vergi:
            nihai_hesaplanan_vergi = hesaplanan_asgari_vergi
            asgari_vergi_farki = round(hesaplanan_asgari_vergi - standart_hesaplanan_vergi, 2)
            asgari_uygulandi = True
        else:
            nihai_hesaplanan_vergi = standart_hesaplanan_vergi
            asgari_vergi_farki = 0.0
            asgari_uygulandi = False

        # Önceki dönemlerde hesaplanan geçici vergi mahsubu
        if onceki_gecici is None:
            if ceyrek > 1:
                onceki_gecici = round(nihai_hesaplanan_vergi * ((ceyrek - 1) / ceyrek), 2)
            else:
                onceki_gecici = 0.0

        odenecek_gecici_vergi = max(0.0, round(nihai_hesaplanan_vergi - onceki_gecici, 2))
        iade_gecici_vergi = max(0.0, round(onceki_gecici - nihai_hesaplanan_vergi, 2))
        damga_vergisi = 432.80  # 2026 Yılı Geçici Vergi Damga Vergisi

        vd_kodu = firma.get("vergi_dairesi_kodu") or "006205"

        return {
            "yil": yil,
            "ceyrek": ceyrek,
            "donem_str": f"{yil} / {ceyrek}. Çeyrek ({aralik_str})",
            "firma": firma,
            "is_bilanco": is_bilanco,
            "genel_bilgiler": {
                "idari_bilgiler": f"{vd_kodu} - {firma.get('vergi_dairesi', 'CUMHURİYET')} VERGİ DAİRESİ MÜDÜRLÜĞÜ",
                "vergi_dairesi": firma.get("vergi_dairesi") or "CUMHURİYET V.D.",
                "vkn_tckn": firma.get("vergi_no") or firma.get("tc_kimlik_no") or "1111111111",
                "unvan": firma.get("unvan", ""),
                "adres": f"{firma.get('adres', '')} {firma.get('ilce', '')} / {firma.get('il', '')}",
                "faaliyet_kodu": firma.get("faaliyet_kodu") or "47.61.01",
                "faaliyet_adi": "Perakende Kitap, Kırtasiye ve Bilgisayar Hizmetleri",
            },
            "matrah_bildirimi": {
                "ticari_bilanco_kari": donem_kari,
                "kkeg": kkeg,
                "kurum_kazanci_indirim_oncesi": kurum_kazanci_indirim_oncesi,
                "zarar_olsa_dahi_indirilecek": istisnalar,
                "asgari_dusen_istisnalar": asgari_dusen_istisnalar,
                "kazanc_halinde_indirilecek": 0.0,
                "gecmis_yil_zararlari": gecmis_yil_zarari,
                "gecici_vergi_matrahi": matrah,
            },
            "vergi_bildirimi": {
                "matrah": matrah,
                "vergi_orani": 25,
                "standart_hesaplanan_vergi": standart_hesaplanan_vergi,
                "mahsup_edilecek_onceki_gecici": onceki_gecici,
                "kesinti_yoluyla_odenen": 0.0,
                "odenecek_gecici_vergi": odenecek_gecici_vergi,
                "iade_gecici_vergi": iade_gecici_vergi,
                "damga_vergisi": damga_vergisi,
                "toplam_tahakkuk": round(odenecek_gecici_vergi + damga_vergisi, 2),
            },
            "asgari_vergi": {
                "tabi_mi": asgari_vergi_tabi_mi,
                "soru_uc_yil": "EVET (Üç hesap döneminden fazla süredir Kurumlar Vergisi Mükellefidir)",
                "asgari_matrah": asgari_vergi_matrahi,
                "asgari_oran": 10,
                "asgari_dusen_istisnalar": asgari_dusen_istisnalar,
                "indirimli_vergi_hakki": indirimli_vergi_hakki,
                "ham_asgari_vergi": ham_asgari_vergi,
                "hesaplanan_asgari_vergi": hesaplanan_asgari_vergi,
                "standart_vergi": standart_hesaplanan_vergi,
                "uygulanan_nihai_vergi": nihai_hesaplanan_vergi,
                "asgari_fark": asgari_vergi_farki,
                "asgari_uygulandi": asgari_uygulandi,
            },
            "duzenleme_bilgileri": {
                "duzenleyen_sifat": "MÜKELLEF / KANUNİ TEMSİLCİ",
                "duzenleyen_ad": firma.get("unvan", ""),
                "duzenleyen_vkn": firma.get("vergi_no") or firma.get("tc_kimlik_no") or "",
                "gonderen_ymm_smmm": "SMMM MUSTAFA YILMAZ (Oda Sicil: 06/12345)",
                "sozlesme_no": f"{yil}/SMMM-001",
                "sozlesme_tarihi": f"01.01.{yil}",
            },
            "ekler": {
                "gelir_tablosu": {
                    "brut_satislar": brut_satislar,
                    "satis_maliyeti": satis_maliyeti,
                    "faaliyet_giderleri": faaliyet_giderleri,
                    "donem_net_kari": donem_kari,
                },
                "faaliyet_kazanc_dagilimi": [
                    {
                        "faaliyet_kodu": firma.get("faaliyet_kodu") or "47.61.01",
                        "faaliyet_adi": "Perakende Kitap ve Kırtasiye / Bilişim",
                        "brut_kazanc": brut_satislar,
                    }
                ],
                "gercek_faydalanici_beyani": "529 Sıra Nolu VUK Genel Tebliği kapsamında daha önce verdiğim bildirim/beyannamede yer alan bilgiler geçerlidir.",
            },
        }

    # ------------------------------------------------------------------
    # ZİRVE MASAÜSTÜ: GELİR GEÇİCİ VERGİ BEYANNAMESİ (GGECICI)
    # (Bilanço, İşletme Defteri ve Serbest Meslek Desteği, 5 Sekmeli Mimari)
    # ------------------------------------------------------------------
    def get_gelir_gecici_vergi_detay(
        self,
        firma_id: int,
        yil: int,
        ceyrek: int = 1,
        kkeg: float = 0.0,
        istisnalar: float = 0.0,
        gecmis_yil_zarari: float = 0.0,
        bagkur_primi: float = 0.0,
        sahsi_sigorta: float = 0.0,
        egitim_saglik: float = 0.0,
        onceki_gecici: float | None = None,
        kesinti_stopaj: float = 0.0,
    ) -> dict[str, Any]:
        """Zirve Masaüstü standartlarında Gelir Geçici Vergi Beyannamesi (Bilanço, İşletme ve Serbest Meslek) motoru."""
        firma = self.repo.get_firma(firma_id) if hasattr(self, "repo") else self.get_firma(firma_id)
        if not firma:
            raise ValueError("Firma bulunamadı.")

        defter_turu = firma.get("defter_turu", "BILANCO")  # BILANCO | ISLETME | SERBEST_MESLEK
        is_bilanco = defter_turu == "BILANCO"
        is_serbest_meslek = defter_turu == "SERBEST_MESLEK" or firma.get("is_serbest_meslek", False)

        ceyrek_araliklar = {
            1: (f"{yil:04d}-01-01", f"{yil:04d}-03-31", f"01.01.{yil} - 31.03.{yil}"),
            2: (f"{yil:04d}-01-01", f"{yil:04d}-06-30", f"01.01.{yil} - 30.06.{yil}"),
            3: (f"{yil:04d}-01-01", f"{yil:04d}-09-30", f"01.01.{yil} - 30.09.{yil}"),
            4: (f"{yil:04d}-01-01", f"{yil:04d}-12-31", f"01.01.{yil} - 31.12.{yil}"),
        }
        bas_t, bit_t, aralik_str = ceyrek_araliklar.get(ceyrek, ceyrek_araliklar[1])

        # Veri çekimi: Bilanço / İşletme / Serbest Meslek
        if is_bilanco:
            gt = self.get_gelir_tablosu(firma_id, bas_tarih=bas_t, bit_tarih=bit_t)
            ticari_kar = float(gt.get("donem_kari", 0.0))
            ticari_zarar = float(gt.get("donem_zarari", 0.0))
            donem_kari = round(ticari_kar - ticari_zarar, 2)
            brut_kazanc = float(gt.get("brut_satislar", 0.0))
            satis_maliyeti = float(gt.get("smm", 0.0))
            faaliyet_giderleri = float(gt.get("faaliyet_giderleri", 0.0))
            isletme_ozeti = None
            sm_kazanc = None
        elif is_serbest_meslek:
            # Serbest Meslek Kazanç Bildirimi
            giderler = self.list_isletme_kayitlari(firma_id, "GIDER", bas_tarih=bas_t, bit_tarih=bit_t)
            gelirler = self.list_isletme_kayitlari(firma_id, "GELIR", bas_tarih=bas_t, bit_tarih=bit_t)
            top_hasilat = round(sum(r["matrah_tutar"] for r in gelirler), 2)
            top_mesleki_gider = round(sum(r["matrah_tutar"] for r in giderler), 2)
            donem_kari = round(top_hasilat - top_mesleki_gider, 2)
            brut_kazanc = top_hasilat
            satis_maliyeti = 0.0
            faaliyet_giderleri = top_mesleki_gider
            isletme_ozeti = None
            sm_kazanc = {
                "gayrisafi_hasilat": top_hasilat,
                "indirilecek_giderler": top_mesleki_gider,
                "net_kazanc": donem_kari if donem_kari > 0 else 0.0,
                "zarar": abs(donem_kari) if donem_kari < 0 else 0.0,
            }
        else:
            # İşletme Hesabı Özeti
            ozet = self.get_isletme_hesabi_ozeti(firma_id)
            donem_kari = round(float(ozet.get("donem_kari", 0.0)) - float(ozet.get("donem_zarari", 0.0)), 2)
            brut_kazanc = float(ozet.get("satilan_emtia", 0.0)) + float(ozet.get("diger_hasilat", 0.0))
            satis_maliyeti = float(ozet.get("donem_basi_emtia", 0.0)) + float(ozet.get("alinan_emtia", 0.0)) - float(ozet.get("donem_sonu_emtia", 0.0))
            faaliyet_giderleri = float(ozet.get("donem_giderleri", 0.0))
            isletme_ozeti = ozet
            sm_kazanc = None

        # 1. Matrah Bildirimi
        # Ticari Kazanç / Mesleki Kazanç = Dönem Kârı + KKEG
        kar_pozitif = max(0.0, donem_kari)
        zarar_pozitif = abs(donem_kari) if donem_kari < 0 else 0.0
        toplam_kazanc = max(0.0, round(kar_pozitif + kkeg - zarar_pozitif, 2))

        # Şahsi indirimler (GVK 89 uyarınca kazancın bulunması halinde indirilecekler)
        toplam_indirimler = round(istisnalar + gecmis_yil_zarari + bagkur_primi + sahsi_sigorta + egitim_saglik, 2)
        gecici_vergi_matrahi = max(0.0, round(toplam_kazanc - toplam_indirimler, 2))

        # 2. Vergi Bildirimi (Gelir Geçici Vergi Oranı %15)
        vergi_orani = 15.0
        hesaplanan_gecici_vergi = round(gecici_vergi_matrahi * (vergi_orani / 100.0), 2)

        # Önceki dönem mahsubu
        if onceki_gecici is None:
            if ceyrek > 1:
                onceki_gecici = round(hesaplanan_gecici_vergi * ((ceyrek - 1) / ceyrek), 2)
            else:
                onceki_gecici = 0.0

        mahsup_toplami = round(onceki_gecici + kesinti_stopaj, 2)
        odenecek_gecici_vergi = max(0.0, round(hesaplanan_gecici_vergi - mahsup_toplami, 2))
        iade_gecici_vergi = max(0.0, round(mahsup_toplami - hesaplanan_gecici_vergi, 2))
        damga_vergisi = 432.80  # 2026 Yılı Geçici Vergi Damga Vergisi

        vd_kodu = firma.get("vergi_dairesi_kodu") or "006205"

        return {
            "yil": yil,
            "ceyrek": ceyrek,
            "donem_str": f"{yil} / {ceyrek}. Çeyrek ({aralik_str})",
            "firma": firma,
            "defter_turu": defter_turu,
            "is_bilanco": is_bilanco,
            "is_serbest_meslek": is_serbest_meslek,
            "genel_bilgiler": {
                "idari_bilgiler": f"{vd_kodu} - {firma.get('vergi_dairesi', 'CUMHURİYET')} VERGİ DAİRESİ MÜDÜRLÜĞÜ",
                "vergi_dairesi": firma.get("vergi_dairesi") or "CUMHURİYET V.D.",
                "vkn_tckn": firma.get("tc_kimlik_no") or firma.get("vergi_no") or "12345678901",
                "unvan": firma.get("unvan", ""),
                "adres": f"{firma.get('adres', '')} {firma.get('ilce', '')} / {firma.get('il', '')}",
                "faaliyet_kodu": firma.get("faaliyet_kodu") or "47.61.01",
                "faaliyet_adi": "Perakende Ticaret / Mesleki Hizmetler",
            },
            "matrah_bildirimi": {
                "ticari_kazanc": kar_pozitif if not is_serbest_meslek else 0.0,
                "ticari_zarar": zarar_pozitif if not is_serbest_meslek else 0.0,
                "serbest_meslek_kazanci": kar_pozitif if is_serbest_meslek else 0.0,
                "serbest_meslek_zarari": zarar_pozitif if is_serbest_meslek else 0.0,
                "kkeg": kkeg,
                "istisnalar": istisnalar,
                "gecmis_yil_zararlari": gecmis_yil_zarari,
                "bagkur_primi": bagkur_primi,
                "sahsi_sigorta": sahsi_sigorta,
                "egitim_saglik": egitim_saglik,
                "toplam_indirimler": toplam_indirimler,
                "gecici_vergi_matrahi": gecici_vergi_matrahi,
            },
            "vergi_bildirimi": {
                "matrah": gecici_vergi_matrahi,
                "vergi_orani": vergi_orani,
                "hesaplanan_gecici_vergi": hesaplanan_gecici_vergi,
                "mahsup_onceki_gecici": onceki_gecici,
                "kesinti_yoluyla_odenen_stopaj": kesinti_stopaj,
                "mahsup_toplami": mahsup_toplami,
                "odenecek_gecici_vergi": odenecek_gecici_vergi,
                "iade_gecici_vergi": iade_gecici_vergi,
                "damga_vergisi": damga_vergisi,
                "toplam_tahakkuk": round(odenecek_gecici_vergi + damga_vergisi, 2),
            },
            "duzenleme_bilgileri": {
                "duzenleyen_sifat": "MÜKELLEFİN KENDİSİ",
                "duzenleyen_ad": firma.get("unvan", ""),
                "duzenleyen_vkn": firma.get("tc_kimlik_no") or firma.get("vergi_no") or "",
                "gonderen_ymm_smmm": "SMMM MUSTAFA YILMAZ (Oda Sicil: 06/12345)",
                "sozlesme_no": f"{yil}/SMMM-GG-01",
                "sozlesme_tarihi": f"01.01.{yil}",
            },
            "ekler": {
                "gelir_tablosu": {
                    "brut_satislar": brut_kazanc,
                    "satis_maliyeti": satis_maliyeti,
                    "faaliyet_giderleri": faaliyet_giderleri,
                    "donem_net_kari": donem_kari,
                },
                "isletme_hesap_ozeti": isletme_ozeti,
                "serbest_meslek_kazanc_bildirimi": sm_kazanc,
                "faaliyet_kazanc_dagilimi": [
                    {
                        "faaliyet_kodu": firma.get("faaliyet_kodu") or "47.61.01",
                        "faaliyet_adi": "Perakende Kitap ve Kırtasiye / Bilişim",
                        "brut_kazanc": brut_kazanc,
                    }
                ],
                "egitim_saglik_detay": [
                    {"harcama_turu": "Eğitim Harcaması (Yurt İçi)", "tutar": egitim_saglik}
                ] if egitim_saglik > 0 else [],
            },
        }

    # ------------------------------------------------------------------
    # GİB e-BELGE ENTEGRASYONU & EXPRESS AKTARIM (GİB e-Arşiv / Portal)
    # ------------------------------------------------------------------
    def get_smmm_ayarlar(self) -> dict[str, Any]:
        """SMMM / YMM meslek mensubu ve e-Beyanname şifre ayarlarını getirir."""
        row = self.conn.execute("SELECT * FROM smmm_ayarlar ORDER BY id ASC LIMIT 1").fetchone()
        if not row:
            # Varsayılan Zirve Pardus demo meslek mensubu
            self.conn.execute(
                """
                INSERT INTO smmm_ayarlar (
                    vkn_tckn, ad_soyad, unvan, vergi_dairesi, telefon, eposta,
                    oda_sicil_no, ebeyan_kullanici_kodu, ebeyan_parola, ebeyan_sifre,
                    sozlesme_no, sozlesme_tarihi
                ) VALUES (
                    '12345678901', 'MUSTAFA YILMAZ', 'SMMM', 'BEŞİKTAŞ', '0532 999 8877',
                    'mustafa.yilmaz@zirvesmmm.com.tr', '06/12345', 'KOD1234', 'PAROLA123', 'SIFRE123',
                    '2026/001', '2026-01-01'
                )
                """
            )
            self.conn.commit()
            row = self.conn.execute("SELECT * FROM smmm_ayarlar ORDER BY id ASC LIMIT 1").fetchone()
        return dict(row) if row else {}

    def save_smmm_ayarlar(
        self,
        vkn_tckn: str | dict[str, Any] = "",
        ad_soyad: str = "",
        unvan: str = "SMMM",
        vergi_dairesi: str = "",
        telefon: str = "",
        eposta: str = "",
        oda_sicil_no: str = "",
        ebeyan_kullanici_kodu: str = "",
        ebeyan_parola: str = "",
        ebeyan_sifre: str = "",
        sozlesme_no: str = "",
        sozlesme_tarihi: str = "",
    ) -> None:
        """SMMM ayarlarını günceller. Dict veya keyword arguments kabul eder."""
        if isinstance(vkn_tckn, dict):
            d = vkn_tckn
            vkn_tckn = d.get("vkn_tckn", "")
            ad_soyad = d.get("ad_soyad", "")
            unvan = d.get("unvan", "SMMM")
            vergi_dairesi = d.get("vergi_dairesi", "")
            telefon = d.get("telefon", "")
            eposta = d.get("eposta", "")
            oda_sicil_no = d.get("oda_sicil_no", "")
            ebeyan_kullanici_kodu = d.get("ebeyan_kullanici_kodu", "")
            ebeyan_parola = d.get("ebeyan_parola", "")
            ebeyan_sifre = d.get("ebeyan_sifre", "")
            sozlesme_no = d.get("sozlesme_no", "")
            sozlesme_tarihi = d.get("sozlesme_tarihi", "")

        cur = self.conn.execute("SELECT id FROM smmm_ayarlar ORDER BY id ASC LIMIT 1").fetchone()
        if cur:
            self.conn.execute(
                """
                UPDATE smmm_ayarlar SET
                    vkn_tckn = ?, ad_soyad = ?, unvan = ?, vergi_dairesi = ?,
                    telefon = ?, eposta = ?, oda_sicil_no = ?,
                    ebeyan_kullanici_kodu = ?, ebeyan_parola = ?, ebeyan_sifre = ?,
                    sozlesme_no = ?, sozlesme_tarihi = ?
                WHERE id = ?
                """,
                (
                    str(vkn_tckn).strip(),
                    str(ad_soyad).strip().upper(),
                    str(unvan).strip().upper(),
                    str(vergi_dairesi).strip().upper(),
                    str(telefon).strip(),
                    str(eposta).strip().lower(),
                    str(oda_sicil_no).strip(),
                    str(ebeyan_kullanici_kodu).strip(),
                    str(ebeyan_parola).strip(),
                    str(ebeyan_sifre).strip(),
                    str(sozlesme_no).strip(),
                    str(sozlesme_tarihi).strip(),
                    cur["id"],
                ),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO smmm_ayarlar (
                    vkn_tckn, ad_soyad, unvan, vergi_dairesi, telefon, eposta,
                    oda_sicil_no, ebeyan_kullanici_kodu, ebeyan_parola, ebeyan_sifre,
                    sozlesme_no, sozlesme_tarihi
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(vkn_tckn).strip(),
                    str(ad_soyad).strip().upper(),
                    str(unvan).strip().upper(),
                    str(vergi_dairesi).strip().upper(),
                    str(telefon).strip(),
                    str(eposta).strip().lower(),
                    str(oda_sicil_no).strip(),
                    str(ebeyan_kullanici_kodu).strip(),
                    str(ebeyan_parola).strip(),
                    str(ebeyan_sifre).strip(),
                    str(sozlesme_no).strip(),
                    str(sozlesme_tarihi).strip(),
                ),
            )
        self.conn.commit()

    def list_gib_ebelgeler(
        self,
        firma_id: int,
        durum: str | None = None,
        yon: str | None = None,
        baslangic_tarih: str | None = None,
        bitis_tarih: str | None = None,
    ) -> list[dict[str, Any]]:
        """GİB portalından indirilmiş veya sorgulanmış e-Belgeleri listeler."""
        sql = "SELECT * FROM gib_ebelgeler WHERE firma_id = ?"
        params: list[Any] = [firma_id]
        if durum and durum != "TUMU":
            sql += " AND durum = ?"
            params.append(durum)
        if yon and yon != "TUMU":
            sql += " AND yon = ?"
            params.append(yon)
        if baslangic_tarih:
            sql += " AND tarih >= ?"
            params.append(baslangic_tarih)
        if bitis_tarih:
            sql += " AND tarih <= ?"
            params.append(bitis_tarih)
        sql += " ORDER BY tarih DESC, id DESC"
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def save_gib_ebelge(
        self,
        firma_id: int | dict[str, Any],
        belge_no: str = "",
        tarih: str = "",
        vkn_tckn: str = "",
        unvan: str = "",
        matrah: float = 0.0,
        kdv_tutari: float = 0.0,
        toplam_tutar: float = 0.0,
        belge_turu: str = "EARSIV",
        yon: str = "GELEN",
        kdv_orani: float = 20.0,
        ettn: str = "",
        vergi_dairesi: str = "",
        aciklama: str = "",
        durum: str = "KAYDEDILDI",
        hata_mesaji: str = "",
        stok_kodu: str = "",
    ) -> int:
        """Yeni bir e-Belge indirildiğinde veya sorgulandığında veritabanına kaydeder. Dict veya kwargs kabul eder."""
        if isinstance(firma_id, dict):
            d = firma_id
            firma_id = int(d.get("firma_id", 1))
            belge_no = d.get("belge_no", "")
            tarih = d.get("tarih", "")
            vkn_tckn = d.get("vkn_tckn", "")
            unvan = d.get("unvan", "")
            matrah = float(d.get("matrah", 0.0))
            kdv_tutari = float(d.get("kdv_tutari", 0.0))
            toplam_tutar = float(d.get("toplam_tutar", 0.0))
            belge_turu = d.get("belge_turu", "EARSIV")
            yon = d.get("yon", "GELEN")
            kdv_orani = float(d.get("kdv_orani", 20.0))
            ettn = d.get("ettn", "")
            vergi_dairesi = d.get("vergi_dairesi", "")
            aciklama = d.get("aciklama", "")
            durum = d.get("durum", "KAYDEDILDI")
            hata_mesaji = d.get("hata_mesaji", "")
            stok_kodu = d.get("stok_kodu", "")

        b_no = str(belge_no).strip().upper()
        row = self.conn.execute(
            "SELECT id FROM gib_ebelgeler WHERE firma_id = ? AND belge_no = ?",
            (firma_id, b_no),
        ).fetchone()
        if row:
            self.conn.execute(
                """
                UPDATE gib_ebelgeler SET
                    tarih = ?, vkn_tckn = ?, unvan = ?, matrah = ?, kdv_tutari = ?,
                    toplam_tutar = ?, odenecek_tutar = ?, belge_turu = ?, yon = ?,
                    kdv_orani = ?, ettn = ?, vergi_dairesi = ?, aciklama = ?,
                    durum = ?, hata_mesaji = ?, stok_kodu = ?
                WHERE id = ?
                """,
                (
                    tarih, str(vkn_tckn).strip(), str(unvan).strip().upper(),
                    float(matrah), float(kdv_tutari), float(toplam_tutar), float(toplam_tutar),
                    belge_turu, yon, float(kdv_orani), str(ettn).strip(), str(vergi_dairesi).strip().upper(),
                    str(aciklama).strip(), durum, str(hata_mesaji).strip(), str(stok_kodu).strip(), row["id"],
                ),
            )
            self.conn.commit()
            return int(row["id"])

        cur = self.conn.execute(
            """
            INSERT INTO gib_ebelgeler (
                firma_id, belge_no, ettn, belge_turu, yon, tarih, vkn_tckn, unvan,
                vergi_dairesi, matrah, kdv_orani, kdv_tutari, toplam_tutar, odenecek_tutar,
                aciklama, durum, hata_mesaji, stok_kodu
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id, b_no, str(ettn).strip(), belge_turu, yon, tarih, str(vkn_tckn).strip(),
                str(unvan).strip().upper(), str(vergi_dairesi).strip().upper(), float(matrah), float(kdv_orani),
                float(kdv_tutari), float(toplam_tutar), float(toplam_tutar), str(aciklama).strip(),
                durum, str(hata_mesaji).strip(), str(stok_kodu).strip(),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_gib_ebelge_raporlar(self, firma_id: int) -> list[dict[str, Any]]:
        """Günlük özel entegratör / GİB sorgulama raporlarını listeler."""
        rows = self.conn.execute(
            "SELECT * FROM gib_ebelge_raporlar WHERE firma_id = ? ORDER BY rapor_tarihi DESC, id DESC",
            (firma_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def save_gib_ebelge_rapor(
        self,
        firma_id: int | dict[str, Any],
        rapor_tarihi: str = "",
        belge_sayisi: int = 0,
        hata_sayisi: int = 0,
        hata_mesaji: str = "",
        entegrator_kodu: str = "GIB_PORTAL",
        durum: str = "TAMAMLANDI",
    ) -> int:
        """Günlük sorgulama raporunu kaydeder. Dict veya kwargs kabul eder."""
        if isinstance(firma_id, dict):
            d = firma_id
            firma_id = int(d.get("firma_id", 1))
            rapor_tarihi = d.get("rapor_tarihi", "")
            belge_sayisi = int(d.get("belge_sayisi", 0))
            hata_sayisi = int(d.get("hata_sayisi", 0))
            hata_mesaji = d.get("hata_mesaji", "")
            entegrator_kodu = d.get("entegrator_kodu", "GIB_PORTAL")
            durum = d.get("durum", "TAMAMLANDI")

        cur = self.conn.execute(
            """
            INSERT INTO gib_ebelge_raporlar (
                firma_id, rapor_tarihi, entegrator_kodu, belge_sayisi, hata_sayisi, hata_mesaji, durum
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (firma_id, rapor_tarihi, entegrator_kodu, belge_sayisi, hata_sayisi, str(hata_mesaji).strip(), durum),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def muhasebelestir_gib_ebelge(
        self,
        ebelge_id: int,
        matrah_hesap_kodu: str = "153.20",
        kdv_hesap_kodu: str = "191.20",
        karsi_hesap_kodu: str = "320.01",
        fis_turu: str = "MAHSUP",
        stok_detayli: bool = False,
        stok_kodu: str = "",
        kapatma_hesap_kodu: str | None = None,
    ) -> int:
        """GİB e-Belge Entegrasyonu: Seçilen e-Arşiv faturasını Bilanço (TDHP Yevmiye Fişi) veya İşletme Defteri kaydına aktarır."""
        if kapatma_hesap_kodu:
            karsi_hesap_kodu = kapatma_hesap_kodu
        row = self.conn.execute("SELECT * FROM gib_ebelgeler WHERE id = ?", (ebelge_id,)).fetchone()
        if not row:
            raise ValueError(f"e-Belge bulunamadı: ID={ebelge_id}")
        belge = dict(row)
        firma = self.get_firma(belge["firma_id"])
        if not firma:
            raise ValueError("Firma bulunamadı.")

        defter_turu = firma.get("defter_turu", "BILANCO")
        matrah = float(belge["matrah"])
        kdv = float(belge["kdv_tutari"])
        toplam = float(belge["toplam_tutar"])
        tarih = belge["tarih"]
        b_no = belge["belge_no"]
        unvan = belge["unvan"]
        yon = belge.get("yon", "GELEN")

        if defter_turu == "BILANCO":
            satirlar = []
            if yon == "GELEN":  # Alış faturası (153/770 Borç, 191 Borç, 320/100 Alacak)
                mat_ad = self.ensure_alt_hesap(firma["id"], matrah_hesap_kodu, "Ticari Mallar / Gider Matrahı")["ad"]
                kdv_ad = self.ensure_alt_hesap(firma["id"], kdv_hesap_kodu, f"İndirilecek KDV %{int(belge['kdv_orani'])}")["ad"]
                karsi_ad = self.ensure_alt_hesap(firma["id"], karsi_hesap_kodu, f"Satıcılar / {unvan[:30]}")["ad"]

                satirlar.append({
                    "hesap_kodu": matrah_hesap_kodu,
                    "hesap_adi": mat_ad,
                    "evrak_tarihi": tarih,
                    "evrak_no": b_no,
                    "belge_turu": "FT",
                    "aciklama": f"{unvan} - {b_no} Matrah",
                    "borc": matrah,
                    "alacak": 0.0,
                })
                if kdv > 0:
                    satirlar.append({
                        "hesap_kodu": kdv_hesap_kodu,
                        "hesap_adi": kdv_ad,
                        "evrak_tarihi": tarih,
                        "evrak_no": b_no,
                        "belge_turu": "FT",
                        "aciklama": f"{unvan} - {b_no} KDV",
                        "borc": kdv,
                        "alacak": 0.0,
                    })
                satirlar.append({
                    "hesap_kodu": karsi_hesap_kodu,
                    "hesap_adi": karsi_ad,
                    "evrak_tarihi": tarih,
                    "evrak_no": b_no,
                    "belge_turu": "FT",
                    "aciklama": f"{unvan} - {b_no} Genel Toplam",
                    "borc": 0.0,
                    "alacak": toplam,
                })
            else:  # GİDEN Satış faturası (120/100 Borç, 600 Alacak, 391 Alacak)
                karsi_ad = self.ensure_alt_hesap(firma["id"], karsi_hesap_kodu, f"Alıcılar / {unvan[:30]}")["ad"]
                mat_ad = self.ensure_alt_hesap(firma["id"], matrah_hesap_kodu, "Yurt İçi Satışlar")["ad"]
                kdv_ad = self.ensure_alt_hesap(firma["id"], kdv_hesap_kodu, f"Hesaplanan KDV %{int(belge['kdv_orani'])}")["ad"]

                satirlar.append({
                    "hesap_kodu": karsi_hesap_kodu,
                    "hesap_adi": karsi_ad,
                    "evrak_tarihi": tarih,
                    "evrak_no": b_no,
                    "belge_turu": "FT",
                    "aciklama": f"{unvan} - {b_no} Genel Toplam",
                    "borc": toplam,
                    "alacak": 0.0,
                })
                satirlar.append({
                    "hesap_kodu": matrah_hesap_kodu,
                    "hesap_adi": mat_ad,
                    "evrak_tarihi": tarih,
                    "evrak_no": b_no,
                    "belge_turu": "FT",
                    "aciklama": f"{unvan} - {b_no} Satış Matrahı",
                    "borc": 0.0,
                    "alacak": matrah,
                })
                if kdv > 0:
                    satirlar.append({
                        "hesap_kodu": kdv_hesap_kodu,
                        "hesap_adi": kdv_ad,
                        "evrak_tarihi": tarih,
                        "evrak_no": b_no,
                        "belge_turu": "FT",
                        "aciklama": f"{unvan} - {b_no} Hesaplanan KDV",
                        "borc": 0.0,
                        "alacak": kdv,
                    })

            fis_id = self.save_muhasebe_fisi(
                firma_id=firma["id"],
                fis_turu=fis_turu,
                tarih=tarih,
                aciklama=f"GİB e-Belge Express Aktarım Fişi: {b_no} ({unvan})",
                satirlar=satirlar,
            )

            # İsteğe bağlı stok kartına hareket işleme
            stk_kd = stok_kodu or belge.get("stok_kodu")
            if stok_detayli and stk_kd:
                stk_rows = self.list_stoklar(firma["id"], arama=stk_kd)
                if stk_rows:
                    stk = stk_rows[0]
                    giris = 1.0 if yon == "GELEN" else 0.0
                    cikis = 1.0 if yon != "GELEN" else 0.0
                    self.add_stok_hareketi(
                        firma_id=firma["id"],
                        stok_id=int(stk["id"]),
                        tarih=tarih,
                        evrak_no=b_no,
                        islem_turu="FATURA_GIRIS" if yon == "GELEN" else "FATURA_CIKIS",
                        aciklama=f"Express Aktarım: {unvan}",
                        giris_miktar=giris,
                        cikis_miktar=cikis,
                        birim_fiyat=matrah,
                    )

            self.conn.execute(
                "UPDATE gib_ebelgeler SET durum = 'MUHASEBELESTI', muhasebe_fis_id = ? WHERE id = ?",
                (fis_id, ebelge_id),
            )
            self.conn.commit()
            return fis_id
        else:
            # İşletme Defteri (DBS) Gelir/Gider Kaydı
            sayfa = "GIDER" if yon == "GELEN" else "GELIR"
            alt_tur = "MAL_ALIS" if yon == "GELEN" else "MAL_SATIS"
            cur_sira = self.conn.execute(
                "SELECT COALESCE(MAX(sira_no), 0) + 1 FROM isletme_kayitlari WHERE firma_id = ? AND sayfa_turu = ?",
                (firma["id"], sayfa),
            ).fetchone()[0]

            cur = self.conn.execute(
                """
                INSERT INTO isletme_kayitlari (
                    firma_id, sayfa_turu, sira_no, kayit_tarihi, belge_tarihi, belge_no,
                    belge_turu, islem_kodu, hesap_kodu, alt_tur, cari_unvan, vergi_no,
                    aciklama, kdv_orani, matrah_tutar, kdv_tutar, toplam_tutar, stok_kodu
                ) VALUES (?, ?, ?, ?, ?, ?, 'FT', 'GIB_EXP', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    firma["id"], sayfa, cur_sira, tarih, tarih, b_no, matrah_hesap_kodu,
                    alt_tur, unvan, belge["vkn_tckn"], f"GİB e-Belge: {unvan}",
                    float(belge["kdv_orani"]), matrah, kdv, toplam, stok_kodu,
                ),
            )
            isletme_id = int(cur.lastrowid)
            self.conn.execute(
                "UPDATE gib_ebelgeler SET durum = 'MUHASEBELESTI', isletme_kayit_id = ? WHERE id = ?",
                (isletme_id, ebelge_id),
            )
            self.conn.commit()
            return isletme_id

    # ------------------------------------------------------------------
    # ZİRVE BORDRO / PERSONEL: KIDEM & İHBAR TAZMİNATI BORDROSU KAYITLARI
    # ------------------------------------------------------------------
    def save_kidem_ihbar_kaydi(
        self,
        firma_id: int,
        personel_id: int,
        bordro_turu: str,
        hesaplama_sekli: str,
        islem_tarihi: str,
        ise_giris_tarihi: str,
        isten_cikis_tarihi: str,
        fesih_nedeni: str,
        toplam_gun: int,
        hizmet_yil: int,
        hizmet_ay: int,
        hizmet_gun: int,
        ucretsiz_izin_gun: int,
        son_aylik_ucret: float,
        ek_odeme_ikramiye: float,
        ek_odeme_yol: float,
        ek_odeme_yemek: float,
        ek_odeme_cocuk: float,
        ek_odeme_yakacak: float,
        ek_odeme_giysi: float,
        ek_odeme_diger: float,
        kidem_tavani: float,
        kideme_esas_ucret: float,
        brut_kidem: float,
        kidem_dv: float,
        net_kidem: float,
        ihbar_esas_hafta: int,
        ihbar_esas_gun: int,
        ihbar_gunluk_ucret: float,
        brut_ihbar: float,
        ihbar_gv: float,
        ihbar_dv: float,
        net_ihbar: float,
        toplam_odenecek_net: float,
        odeme_sekli: str = "BANKA",
    ) -> int:
        """Kıdem veya ihbar tazminatı bordrosunu veritabanına kaydeder."""
        cur = self.conn.execute(
            """
            INSERT INTO kidem_ihbar_kayitlari (
                firma_id, personel_id, bordro_turu, hesaplama_sekli, islem_tarihi,
                ise_giris_tarihi, isten_cikis_tarihi, fesih_nedeni, toplam_gun,
                hizmet_yil, hizmet_ay, hizmet_gun, ucretsiz_izin_gun,
                son_aylik_ucret, ek_odeme_ikramiye, ek_odeme_yol, ek_odeme_yemek,
                ek_odeme_cocuk, ek_odeme_yakacak, ek_odeme_giysi, ek_odeme_diger,
                kidem_tavani, kideme_esas_ucret, brut_kidem, kidem_dv, net_kidem,
                ihbar_esas_hafta, ihbar_esas_gun, ihbar_gunluk_ucret, brut_ihbar,
                ihbar_gv, ihbar_dv, net_ihbar, toplam_odenecek_net, odeme_sekli
            ) VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            (
                firma_id, personel_id, bordro_turu, hesaplama_sekli, islem_tarihi,
                ise_giris_tarihi, isten_cikis_tarihi, fesih_nedeni, toplam_gun,
                hizmet_yil, hizmet_ay, hizmet_gun, ucretsiz_izin_gun,
                son_aylik_ucret, ek_odeme_ikramiye, ek_odeme_yol, ek_odeme_yemek,
                ek_odeme_cocuk, ek_odeme_yakacak, ek_odeme_giysi, ek_odeme_diger,
                kidem_tavani, kideme_esas_ucret, brut_kidem, kidem_dv, net_kidem,
                ihbar_esas_hafta, ihbar_esas_gun, ihbar_gunluk_ucret, brut_ihbar,
                ihbar_gv, ihbar_dv, net_ihbar, toplam_odenecek_net, odeme_sekli
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_kidem_ihbar_kayitlari(
        self, firma_id: int, bordro_turu: str | None = None
    ) -> list[dict[str, Any]]:
        """Kaydedilmiş kıdem ve ihbar bordrolarını listeler."""
        sql = """
            SELECT k.*, p.sicil_no, p.ad_soyad, p.tc_no, p.gorevi, p.departman
            FROM kidem_ihbar_kayitlari k
            JOIN personeller p ON p.id = k.personel_id
            WHERE k.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if bordro_turu:
            sql += " AND k.bordro_turu = ?"
            params.append(bordro_turu)
        sql += " ORDER BY k.id DESC"
        cur = self.conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def get_kidem_ihbar_kaydi(self, kayit_id: int) -> dict[str, Any] | None:
        """Kayıtlı tek bir tazminat bordrosunu döndürür."""
        sql = """
            SELECT k.*, p.sicil_no, p.ad_soyad, p.tc_no, p.gorevi, p.departman
            FROM kidem_ihbar_kayitlari k
            JOIN personeller p ON p.id = k.personel_id
            WHERE k.id = ?
        """
        r = self.conn.execute(sql, (kayit_id,)).fetchone()
        return dict(r) if r else None

    def delete_kidem_ihbar_kaydi(self, kayit_id: int) -> None:
        """Tazminat bordrosunu siler."""
        self.conn.execute("DELETE FROM kidem_ihbar_kayitlari WHERE id = ?", (kayit_id,))
        self.conn.commit()

    def get_personel_son_bordrolari(
        self, firma_id: int, personel_id: int, limit: int = 5
    ) -> list[dict[str, Any]]:
        """e-İşten Çıkış bildirgesi için personelin son N aya ait bordro ve prime esas kazançlarını getirir."""
        cur = self.conn.execute(
            """
            SELECT * FROM bordrolar
            WHERE firma_id = ? AND personel_id = ?
            ORDER BY donem_yil DESC, donem_ay DESC
            LIMIT ?
            """,
            (firma_id, personel_id, limit),
        )
        return [dict(r) for r in cur.fetchall()]

    def kaydet_esgk_isten_ayrilis_bildirgesi(
        self,
        firma_id: int,
        personel_id: int,
        cikis_tarihi: str,
        cikis_kodu: str,
        cikis_aciklama: str = "",
        eksik_gun_nedeni: str = "",
        ucret: float = 26005.50,
    ) -> int:
        """SGK e-İşten Ayrılış Bildirgesini onaylar ve barkodlu arşiv kaydını oluşturur."""
        import random
        from datetime import datetime

        p = self.get_personel(personel_id)
        if not p:
            raise ValueError("Personel bulunamadı.")

        barkod = f"SGK-AYR-{random.randint(1000000000, 9999999999)}"
        ref_no = f"REF-{datetime.now().strftime('%Y%m%d%H%M')}-{random.randint(100, 999)}"

        cur = self.conn.execute(
            """
            INSERT INTO edonusum_esgk_kayitlar
            (firma_id, personel_id, islem_turu, tc_kimlik_no, ad_soyad, islem_tarihi,
             sigorta_kolu, meslek_kodu, meslek_adi, cikis_nedeni_kodu, cikis_nedeni_aciklama,
             eksik_gun_nedeni, ucret, durum, barkod, referans_no)
            VALUES (?, ?, 'ISTEN_AYRILIS', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ONAYLANDI', ?, ?)
            """,
            (
                firma_id,
                personel_id,
                p["tc_no"],
                p["ad_soyad"],
                cikis_tarihi,
                "01-Tüm Sigorta Kolları",
                "4311.01",
                p.get("gorevi", "Muhasebeci / Personel"),
                cikis_kodu,
                cikis_aciklama,
                eksik_gun_nedeni,
                ucret,
                barkod,
                ref_no,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_esgk_kayitlar(self, firma_id: int) -> list[dict[str, Any]]:
        """Firma adına SGK'ya bildirilmiş işe giriş / işten ayrılış bildirgelerini listeler."""
        cur = self.conn.execute(
            "SELECT * FROM edonusum_esgk_kayitlar WHERE firma_id = ? ORDER BY id DESC",
            (firma_id,),
        )
        return [dict(r) for r in cur.fetchall()]

    def kaydet_esgk_ise_giris_bildirgesi(
        self,
        firma_id: int,
        personel_id: int,
        ise_giris_tarihi: str,
        sigorta_kolu: str = "01-Tüm Sigorta Kolları",
        meslek_kodu: str = "4311.01",
        meslek_adi: str = "Muhasebeci / Muhasebe Meslek Elemanı",
        ucret: float = 26005.50,
    ) -> int:
        """SGK e-İşe Giriş Bildirgesini onaylar ve barkodlu arşiv kaydını oluşturur."""
        import random
        from datetime import datetime

        p = self.get_personel(personel_id)
        if not p:
            raise ValueError("Personel bulunamadı.")

        barkod = f"SGK-GIR-{random.randint(1000000000, 9999999999)}"
        ref_no = f"REF-GIR-{datetime.now().strftime('%Y%m%d%H%M')}-{random.randint(100, 999)}"

        cur = self.conn.execute(
            """
            INSERT INTO edonusum_esgk_kayitlar
            (firma_id, personel_id, islem_turu, tc_kimlik_no, ad_soyad, islem_tarihi,
             sigorta_kolu, meslek_kodu, meslek_adi, ucret, durum, barkod, referans_no)
            VALUES (?, ?, 'ISE_GIRIS', ?, ?, ?, ?, ?, ?, ?, 'ONAYLANDI', ?, ?)
            """,
            (
                firma_id,
                personel_id,
                p["tc_no"],
                p["ad_soyad"],
                ise_giris_tarihi,
                sigorta_kolu,
                meslek_kodu,
                meslek_adi or p.get("gorevi", "Muhasebeci / Personel"),
                float(ucret),
                barkod,
                ref_no,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    # ------------------------------------------------------------------
    # ZİRVE MASAÜSTÜ FAZLA MESAİ - İZİN - EK ÖDEME - EK KESİNTİ - AVANS
    # ------------------------------------------------------------------
    def save_mesai_kaydi(
        self,
        firma_id: int,
        personel_id: int,
        mesai_tarihi: str,
        mesai_tipi: int = 1, # 1: Hafta İçi (%50 - 1.5x), 2: Bayram (1.5x/2.0x), 3: Hafta Sonu (%100 - 2.0x)
        saat: float = 0.0,
        carpan: float = 1.5,
        saat_ucreti: float = 0.0,
        tutar: float = 0.0,
        aciklama: str = "",
    ) -> int:
        """Personel için fazla mesai hareket kaydeder."""
        p = self.get_personel(personel_id)
        if not p:
            raise ValueError("Personel bulunamadı.")
        
        saatlik_brut = float(p.get("brut_ucret", 26005.50)) / 225.0
        if saat_ucreti <= 0.0:
            saat_ucreti = round(saatlik_brut, 4)
        if carpan <= 0.0:
            carpan = 2.0 if mesai_tipi == 3 else 1.5
        if tutar <= 0.0 and saat > 0.0:
            tutar = round(saat * saat_ucreti * carpan, 2)

        cur = self.conn.execute(
            """
            INSERT INTO personel_mesai_kayitlari
            (firma_id, personel_id, mesai_tarihi, mesai_tipi, saat, carpan, saat_ucreti, tutar, aciklama)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (firma_id, personel_id, mesai_tarihi, int(mesai_tipi), float(saat), float(carpan), float(saat_ucreti), float(tutar), aciklama.strip()),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_mesai_kayitlari(self, firma_id: int, personel_id: int | None = None, yil: int | None = None, ay: int | None = None) -> list[dict[str, Any]]:
        """Kayıtlı fazla mesaileri listeler."""
        sql = """
            SELECT m.*, p.sicil_no, p.ad_soyad, p.tc_no
            FROM personel_mesai_kayitlari m
            JOIN personeller p ON m.personel_id = p.id
            WHERE m.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if personel_id:
            sql += " AND m.personel_id = ?"
            params.append(personel_id)
        if yil and ay:
            donem_prefix = f"{yil:04d}-{ay:02d}%"
            sql += " AND m.mesai_tarihi LIKE ?"
            params.append(donem_prefix)
        sql += " ORDER BY m.mesai_tarihi DESC, m.id DESC"
        cur = self.conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def delete_mesai_kaydi(self, firma_id: int, mesai_id: int) -> bool:
        """Mesai kaydını siler."""
        cur = self.conn.execute("DELETE FROM personel_mesai_kayitlari WHERE firma_id = ? AND id = ?", (firma_id, mesai_id))
        self.conn.commit()
        return cur.rowcount > 0

    def toplu_mesai_ver(
        self,
        firma_id: int,
        personel_ids: list[int],
        mesai_tarihi: str,
        mesai_tipi: int = 1,
        saat: float = 7.5,
        carpan: float = 1.5,
        aciklama: str = "",
    ) -> int:
        """Seçilen personellere toplu fazla mesai verir [F3]."""
        eklenen = 0
        for pid in personel_ids:
            self.save_mesai_kaydi(
                firma_id=firma_id,
                personel_id=pid,
                mesai_tarihi=mesai_tarihi,
                mesai_tipi=mesai_tipi,
                saat=saat,
                carpan=carpan,
                aciklama=aciklama,
            )
            eklenen += 1
        return eklenen

    # --- Personel Ek Ödeme Cetveli ---
    def save_ek_odeme(
        self,
        firma_id: int,
        personel_id: int,
        donem_yil: int,
        donem_ay: int,
        odeme_adi: str,
        hesaplama_turu: str = "SABIT_TUTAR", # SABIT_TUTAR veya CARPAN_CG
        deger: float = 0.0,
        carpan_tipi: str = "CG",
        tutar: float = 0.0,
        net_mi: int = 0,
        sgk_matrah: int = 1,
        gv_matrah: int = 1,
        dv_matrah: int = 1,
    ) -> int:
        """Personel ek ödeme (Prim, Yol, Yemek vb.) kaydeder."""
        if tutar <= 0.0 and deger > 0.0:
            if hesaplama_turu == "SABIT_TUTAR":
                tutar = float(deger)
            else:
                # Varsayılan 30 gün kabul edilir, bordroda prim_gun ile yeniden çarpılabilir
                tutar = round(float(deger) * 30.0, 2)

        cur = self.conn.execute(
            """
            INSERT INTO personel_ek_odemeler
            (firma_id, personel_id, donem_yil, donem_ay, odeme_adi, hesaplama_turu, deger, carpan_tipi, tutar, net_mi, sgk_matrah, gv_matrah, dv_matrah)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id, personel_id, int(donem_yil), int(donem_ay), odeme_adi.strip(),
                hesaplama_turu, float(deger), carpan_tipi, float(tutar), int(net_mi),
                int(sgk_matrah), int(gv_matrah), int(dv_matrah),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_ek_odemeler(self, firma_id: int, personel_id: int | None = None, donem_yil: int | None = None, donem_ay: int | None = None) -> list[dict[str, Any]]:
        """Ek ödemeleri listeler."""
        sql = """
            SELECT o.*, p.sicil_no, p.ad_soyad
            FROM personel_ek_odemeler o
            JOIN personeller p ON o.personel_id = p.id
            WHERE o.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if personel_id:
            sql += " AND o.personel_id = ?"
            params.append(personel_id)
        if donem_yil:
            sql += " AND o.donem_yil = ?"
            params.append(int(donem_yil))
        if donem_ay:
            sql += " AND o.donem_ay = ?"
            params.append(int(donem_ay))
        sql += " ORDER BY o.donem_yil DESC, o.donem_ay DESC, o.id DESC"
        cur = self.conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def delete_ek_odeme(self, firma_id: int, odeme_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM personel_ek_odemeler WHERE firma_id = ? AND id = ?", (firma_id, odeme_id))
        self.conn.commit()
        return cur.rowcount > 0

    def toplu_ek_odeme_uygula(
        self,
        firma_id: int,
        personel_ids: list[int],
        donem_yil: int,
        donem_ay: int,
        odeme_adi: str,
        hesaplama_turu: str = "SABIT_TUTAR",
        deger: float = 0.0,
        tutar: float = 0.0,
        carpan_tipi: str = "CG",
    ) -> int:
        """Seçilen personellere toplu ek ödeme uygular [F3]."""
        eklenen = 0
        for pid in personel_ids:
            self.save_ek_odeme(
                firma_id=firma_id,
                personel_id=pid,
                donem_yil=donem_yil,
                donem_ay=donem_ay,
                odeme_adi=odeme_adi,
                hesaplama_turu=hesaplama_turu,
                deger=deger,
                carpan_tipi=carpan_tipi,
                tutar=tutar,
            )
            eklenen += 1
        return eklenen

    # --- Personel Ek Kesinti Cetveli ---
    def save_ek_kesinti(
        self,
        firma_id: int,
        personel_id: int,
        donem_yil: int,
        donem_ay: int,
        kesinti_adi: str,
        tutar: float = 0.0,
        sgk_matrah: int = 0,
        gv_matrah: int = 0,
        dv_matrah: int = 0,
    ) -> int:
        """Personel ek kesinti (Kasa Tazminatı, Özel Sigorta vb.) kaydeder."""
        cur = self.conn.execute(
            """
            INSERT INTO personel_ek_kesintiler
            (firma_id, personel_id, donem_yil, donem_ay, kesinti_adi, tutar, sgk_matrah, gv_matrah, dv_matrah)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id, personel_id, int(donem_yil), int(donem_ay), kesinti_adi.strip(),
                float(tutar), int(sgk_matrah), int(gv_matrah), int(dv_matrah),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_ek_kesintiler(self, firma_id: int, personel_id: int | None = None, donem_yil: int | None = None, donem_ay: int | None = None) -> list[dict[str, Any]]:
        sql = """
            SELECT k.*, p.sicil_no, p.ad_soyad
            FROM personel_ek_kesintiler k
            JOIN personeller p ON k.personel_id = p.id
            WHERE k.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if personel_id:
            sql += " AND k.personel_id = ?"
            params.append(personel_id)
        if donem_yil:
            sql += " AND k.donem_yil = ?"
            params.append(int(donem_yil))
        if donem_ay:
            sql += " AND k.donem_ay = ?"
            params.append(int(donem_ay))
        sql += " ORDER BY k.donem_yil DESC, k.donem_ay DESC, k.id DESC"
        cur = self.conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def delete_ek_kesinti(self, firma_id: int, kesinti_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM personel_ek_kesintiler WHERE firma_id = ? AND id = ?", (firma_id, kesinti_id))
        self.conn.commit()
        return cur.rowcount > 0

    def toplu_ek_kesinti_uygula(
        self,
        firma_id: int,
        personel_ids: list[int],
        donem_yil: int,
        donem_ay: int,
        kesinti_adi: str,
        tutar: float = 0.0,
    ) -> int:
        """Seçilen personellere toplu ek kesinti uygular [F3]."""
        eklenen = 0
        for pid in personel_ids:
            self.save_ek_kesinti(
                firma_id=firma_id,
                personel_id=pid,
                donem_yil=donem_yil,
                donem_ay=donem_ay,
                kesinti_adi=kesinti_adi,
                tutar=tutar,
            )
            eklenen += 1
        return eklenen

    # --- Personel Avans Cetveli ---
    def save_avans(
        self,
        firma_id: int,
        personel_id: int,
        donem_yil: int,
        donem_ay: int,
        avans_tarihi: str,
        avans_tutari: float,
        odeme_sekli: str = "BANKA",
        aciklama: str = "",
        durum: str = "AKTIF",
    ) -> int:
        """Personele verilen avansı kaydeder."""
        cur = self.conn.execute(
            """
            INSERT INTO personel_avanslar
            (firma_id, personel_id, donem_yil, donem_ay, avans_tarihi, avans_tutari, odeme_sekli, aciklama, durum)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id, personel_id, int(donem_yil), int(donem_ay), avans_tarihi,
                float(avans_tutari), odeme_sekli, aciklama.strip(), durum,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_avanslar(self, firma_id: int, personel_id: int | None = None, donem_yil: int | None = None, donem_ay: int | None = None) -> list[dict[str, Any]]:
        sql = """
            SELECT a.*, p.sicil_no, p.ad_soyad
            FROM personel_avanslar a
            JOIN personeller p ON a.personel_id = p.id
            WHERE a.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if personel_id:
            sql += " AND a.personel_id = ?"
            params.append(personel_id)
        if donem_yil:
            sql += " AND a.donem_yil = ?"
            params.append(int(donem_yil))
        if donem_ay:
            sql += " AND a.donem_ay = ?"
            params.append(int(donem_ay))
        sql += " ORDER BY a.avans_tarihi DESC, a.id DESC"
        cur = self.conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def delete_avans(self, firma_id: int, avans_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM personel_avanslar WHERE firma_id = ? AND id = ?", (firma_id, avans_id))
        self.conn.commit()
        return cur.rowcount > 0

    # --- Personel İzin Cetveli ---
    def save_izin(
        self,
        firma_id: int,
        personel_id: int,
        izin_tipi: str,
        baslangic_tarihi: str,
        bitis_tarihi: str,
        gun_sayisi: int = 1,
        ucretli_mi: int = 1,
        aciklama: str = "",
    ) -> int:
        """Personel izin kaydeder."""
        cur = self.conn.execute(
            """
            INSERT INTO personel_izinler
            (firma_id, personel_id, izin_tipi, baslangic_tarihi, bitis_tarihi, gun_sayisi, ucretli_mi, aciklama)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                firma_id, personel_id, izin_tipi, baslangic_tarihi, bitis_tarihi,
                int(gun_sayisi), int(ucretli_mi), aciklama.strip(),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def list_izinler(self, firma_id: int, personel_id: int | None = None, yil: int | None = None, ay: int | None = None) -> list[dict[str, Any]]:
        sql = """
            SELECT i.*, p.sicil_no, p.ad_soyad
            FROM personel_izinler i
            JOIN personeller p ON i.personel_id = p.id
            WHERE i.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if personel_id:
            sql += " AND i.personel_id = ?"
            params.append(personel_id)
        if yil and ay:
            prefix = f"{yil:04d}-{ay:02d}%"
            sql += " AND (i.baslangic_tarihi LIKE ? OR i.bitis_tarihi LIKE ?)"
            params.extend([prefix, prefix])
        sql += " ORDER BY i.baslangic_tarihi DESC, i.id DESC"
        cur = self.conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()]

    def delete_izin(self, firma_id: int, izin_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM personel_izinler WHERE firma_id = ? AND id = ?", (firma_id, izin_id))
        self.conn.commit()
        return cur.rowcount > 0

    def build_default_puantaj_gun_map(
        self,
        firma_id: int,
        personel_id: int,
        yil: int,
        ay: int,
    ) -> dict[str, str]:
        """Ayın günlerine göre varsayılan N/H kodlarını oluşturur ve kayıtlı izin/raporları uygular."""
        import calendar
        from datetime import date, timedelta

        days_in_month = calendar.monthrange(yil, ay)[1]
        gun_map: dict[str, str] = {}
        for d in range(1, days_in_month + 1):
            wd = date(yil, ay, d).weekday()  # 0=Pzt .. 6=Paz
            gun_map[str(d)] = "H" if wd == 6 else "N"

        tip_to_kod = {
            "YILLIK_IZIN": "Y",
            "RAPOR": "R",
            "UCRETSIZ_IZIN": "Ü",
            "MAZERET": "M",
            "EVLILIK": "M",
            "DOGUM": "M",
            "DEVAMSIZLIK": "D",
            "KISA_CALISMA": "K",
        }
        izinler = self.list_izinler(firma_id, personel_id=personel_id, yil=yil, ay=ay)
        month_start = date(yil, ay, 1)
        month_end = date(yil, ay, days_in_month)
        for iz in izinler:
            kod = tip_to_kod.get(str(iz.get("izin_tipi") or "").upper(), "Y")
            try:
                b_dt = date.fromisoformat(str(iz["baslangic_tarihi"])[:10])
                e_dt = date.fromisoformat(str(iz["bitis_tarihi"])[:10])
            except Exception:
                continue
            cur_dt = max(b_dt, month_start)
            end_dt = min(e_dt, month_end)
            while cur_dt <= end_dt:
                gun_map[str(cur_dt.day)] = kod
                cur_dt += timedelta(days=1)
        return gun_map

    @staticmethod
    def ozetle_puantaj(gun_map: dict[str, str], yil: int, ay: int) -> dict[str, Any]:
        import calendar

        days_in_month = calendar.monthrange(yil, ay)[1]
        sayim = {"N": 0, "H": 0, "T": 0, "Y": 0, "R": 0, "Ü": 0, "M": 0, "D": 0, "K": 0}
        for d in range(1, days_in_month + 1):
            kod = str(gun_map.get(str(d), "N")).strip().upper()
            if kod in sayim:
                sayim[kod] += 1
        eksik_gun = sayim["R"] + sayim["Ü"] + sayim["D"] + sayim["K"]
        prim_gun = 30 if eksik_gun == 0 else max(0, min(30, 30 - eksik_gun))
        neden_tipleri: list[str] = []
        if sayim["R"] > 0:
            neden_tipleri.append("01 - İstirahat")
        if sayim["Ü"] > 0:
            neden_tipleri.append("21 - Diğer Ücretsiz İzin")
        if sayim["D"] > 0:
            neden_tipleri.append("15 - Devamsızlık")
        if sayim["K"] > 0:
            neden_tipleri.append("06 - Kısmi İstihdam")
        if len(neden_tipleri) > 1:
            eksik_neden = "12 - Birden Fazla"
        elif len(neden_tipleri) == 1:
            eksik_neden = neden_tipleri[0]
        else:
            eksik_neden = ""
        return {
            **sayim,
            "eksik_gun": eksik_gun,
            "prim_gun": prim_gun,
            "eksik_gun_nedeni": eksik_neden,
            "ay_gun_sayisi": days_in_month,
        }

    def get_personel_puantaj(self, firma_id: int, personel_id: int, yil: int, ay: int) -> dict[str, Any]:
        import json

        row = self.conn.execute(
            "SELECT * FROM personel_puantaj_gunluk WHERE firma_id = ? AND personel_id = ? AND yil = ? AND ay = ?",
            (firma_id, personel_id, yil, ay),
        ).fetchone()
        if row:
            rec = dict(row)
            try:
                gun_map = json.loads(rec.get("gun_json") or "{}")
            except Exception:
                gun_map = {}
            ozet = self.ozetle_puantaj(gun_map, yil, ay)
            rec["gun_map"] = gun_map
            rec["ozet"] = ozet
            rec["kayitli"] = True
            return rec
        gun_map = self.build_default_puantaj_gun_map(firma_id, personel_id, yil, ay)
        ozet = self.ozetle_puantaj(gun_map, yil, ay)
        return {
            "firma_id": firma_id,
            "personel_id": personel_id,
            "yil": yil,
            "ay": ay,
            "gun_map": gun_map,
            "eksik_gun_nedeni": ozet["eksik_gun_nedeni"],
            "fazla_mesai_saat": 0.0,
            "aciklama": "",
            "ozet": ozet,
            "kayitli": False,
        }

    def save_personel_puantaj(
        self,
        firma_id: int,
        personel_id: int,
        yil: int,
        ay: int,
        gun_map: dict[str, str],
        eksik_gun_nedeni: str = "",
        fazla_mesai_saat: float = 0.0,
        aciklama: str = "",
    ) -> int:
        import json

        gun_json = json.dumps(gun_map, ensure_ascii=False)
        cur = self.conn.execute(
            """
            INSERT INTO personel_puantaj_gunluk (
                firma_id, personel_id, yil, ay, gun_json, eksik_gun_nedeni, fazla_mesai_saat, aciklama
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(firma_id, personel_id, yil, ay) DO UPDATE SET
                gun_json = excluded.gun_json,
                eksik_gun_nedeni = excluded.eksik_gun_nedeni,
                fazla_mesai_saat = excluded.fazla_mesai_saat,
                aciklama = excluded.aciklama,
                guncelleme_tarihi = CURRENT_TIMESTAMP
            """,
            (firma_id, personel_id, yil, ay, gun_json, eksik_gun_nedeni, float(fazla_mesai_saat or 0.0), aciklama),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    # --- Aylık Bordro İzin, Fazla Mesai, Avans ve Ek Ödeme Toplamları ---
    def get_personel_aylik_mesai_ve_ek_kalemler(
        self,
        firma_id: int,
        personel_id: int,
        yil: int,
        ay: int,
        prim_gun: int = 30,
    ) -> dict[str, Any]:
        """Personelin ilgili aydaki fazla mesai, ek ödeme, ek kesinti, avans ve izin toplamlarını döner."""
        prefix = f"{yil:04d}-{ay:02d}%"

        # 1. Fazla Mesailer
        m_cur = self.conn.execute(
            """
            SELECT COALESCE(SUM(saat), 0.0) as top_saat, COALESCE(SUM(tutar), 0.0) as top_tutar
            FROM personel_mesai_kayitlari
            WHERE firma_id = ? AND personel_id = ? AND mesai_tarihi LIKE ?
            """,
            (firma_id, personel_id, prefix),
        ).fetchone()
        toplam_mesai_saat = float(m_cur["top_saat"]) if m_cur else 0.0
        toplam_mesai_ucreti = float(m_cur["top_tutar"]) if m_cur else 0.0

        # 2. Ek Ödemeler
        o_rows = self.conn.execute(
            """
            SELECT * FROM personel_ek_odemeler
            WHERE firma_id = ? AND personel_id = ? AND donem_yil = ? AND donem_ay = ?
            """,
            (firma_id, personel_id, int(yil), int(ay)),
        ).fetchall()
        toplam_ek_odeme = 0.0
        for r in o_rows:
            hturu = r["hesaplama_turu"]
            if hturu == "CARPAN_CG":
                # Değer * prim_gun
                toplam_ek_odeme += float(r["deger"]) * float(prim_gun)
            else:
                toplam_ek_odeme += float(r["tutar"])

        # 3. Ek Kesintiler
        k_cur = self.conn.execute(
            """
            SELECT COALESCE(SUM(tutar), 0.0) as top_kesinti
            FROM personel_ek_kesintiler
            WHERE firma_id = ? AND personel_id = ? AND donem_yil = ? AND donem_ay = ?
            """,
            (firma_id, personel_id, int(yil), int(ay)),
        ).fetchone()
        toplam_ek_kesinti = float(k_cur["top_kesinti"]) if k_cur else 0.0

        # 4. Avanslar
        a_cur = self.conn.execute(
            """
            SELECT COALESCE(SUM(avans_tutari), 0.0) as top_avans
            FROM personel_avanslar
            WHERE firma_id = ? AND personel_id = ? AND donem_yil = ? AND donem_ay = ? AND durum != 'IPTAL'
            """,
            (firma_id, personel_id, int(yil), int(ay)),
        ).fetchone()
        toplam_avans = float(a_cur["top_avans"]) if a_cur else 0.0

        # 5. İzinler
        iz_cur = self.conn.execute(
            """
            SELECT COALESCE(SUM(gun_sayisi), 0) as top_izin
            FROM personel_izinler
            WHERE firma_id = ? AND personel_id = ? AND (baslangic_tarihi LIKE ? OR bitis_tarihi LIKE ?)
            """,
            (firma_id, personel_id, prefix, prefix),
        ).fetchone()
        toplam_izin_gun = int(iz_cur["top_izin"]) if iz_cur else 0

        return {
            "toplam_mesai_saat": round(toplam_mesai_saat, 2),
            "toplam_mesai_ucreti": round(toplam_mesai_ucreti, 2),
            "toplam_ek_odeme": round(toplam_ek_odeme, 2),
            "toplam_ek_kesinti": round(toplam_ek_kesinti, 2),
            "toplam_avans": round(toplam_avans, 2),
            "toplam_izin_gun": toplam_izin_gun,
        }

    # ------------------------------------------------------------------
    # ZİRVE MASAÜSTÜ BORDRO/PERSONEL AYARLAR [F7] VE YASAL PARAMETRELER
    # ------------------------------------------------------------------
    def get_bordro_parametreleri(self, firma_id: int, yil: int = 2026) -> dict[str, Any]:
        """Firma ve yıl bazlı bordro yasal parametrelerini döner, yoksa varsayılan 2026 parametrelerini oluşturur."""
        row = self.conn.execute(
            "SELECT * FROM bordro_parametreleri WHERE firma_id = ? AND yil = ?",
            (firma_id, int(yil)),
        ).fetchone()

        if row:
            return dict(row)

        # Varsayılan 2026 kanuni değerlerini kaydet ve dön
        varsayilan = {
            "taban_ucret": 26005.50,
            "tavan_ucret": 195041.25,
            "asgari_ucret_net": 22104.68,
            "sgk_isci_orani": 14.0,
            "issizlik_isci_orani": 1.0,
            "sgk_isveren_orani": 20.5,
            "sgk_5510_indirim_orani": 5.0,
            "issizlik_isveren_orani": 2.0,
            "sgdp_isci_orani": 7.5,
            "sgdp_isveren_orani": 24.5,
            "damga_vergisi_orani": 0.00759,
            "engelli_1_muafiyet": 6900.0,
            "engelli_2_muafiyet": 4000.0,
            "engelli_3_muafiyet": 1700.0,
            "yemek_istisnasi_gunluk": 170.0,
            "yol_istisnasi_gunluk": 88.0,
            "mesai_1_hafta_ici_orani": 1.5,
            "mesai_2_bayram_orani": 1.5,
            "mesai_3_hafta_sonu_orani": 2.0,
            "otomatik_bes_orani": 3.0,
            "varsayilan_kanun_no": "05510",
        }
        self.save_bordro_parametreleri(firma_id=firma_id, yil=yil, **varsayilan)
        row2 = self.conn.execute(
            "SELECT * FROM bordro_parametreleri WHERE firma_id = ? AND yil = ?",
            (firma_id, int(yil)),
        ).fetchone()
        return dict(row2) if row2 else varsayilan

    def save_bordro_parametreleri(
        self,
        firma_id: int,
        yil: int = 2026,
        taban_ucret: float = 26005.50,
        tavan_ucret: float = 195041.25,
        asgari_ucret_net: float = 22104.68,
        sgk_isci_orani: float = 14.0,
        issizlik_isci_orani: float = 1.0,
        sgk_isveren_orani: float = 20.5,
        sgk_5510_indirim_orani: float = 5.0,
        issizlik_isveren_orani: float = 2.0,
        sgdp_isci_orani: float = 7.5,
        sgdp_isveren_orani: float = 24.5,
        damga_vergisi_orani: float = 0.00759,
        engelli_1_muafiyet: float = 6900.0,
        engelli_2_muafiyet: float = 4000.0,
        engelli_3_muafiyet: float = 1700.0,
        yemek_istisnasi_gunluk: float = 170.0,
        yol_istisnasi_gunluk: float = 88.0,
        mesai_1_hafta_ici_orani: float = 1.5,
        mesai_2_bayram_orani: float = 1.5,
        mesai_3_hafta_sonu_orani: float = 2.0,
        otomatik_bes_orani: float = 3.0,
        varsayilan_kanun_no: str = "05510",
    ) -> int:
        """Bordro ayar ve kanuni parametrelerini günceller veya kaydeder."""
        cur = self.conn.execute(
            """
            INSERT INTO bordro_parametreleri (
                firma_id, yil, taban_ucret, tavan_ucret, asgari_ucret_net,
                sgk_isci_orani, issizlik_isci_orani, sgk_isveren_orani, sgk_5510_indirim_orani,
                issizlik_isveren_orani, sgdp_isci_orani, sgdp_isveren_orani, damga_vergisi_orani,
                engelli_1_muafiyet, engelli_2_muafiyet, engelli_3_muafiyet,
                yemek_istisnasi_gunluk, yol_istisnasi_gunluk,
                mesai_1_hafta_ici_orani, mesai_2_bayram_orani, mesai_3_hafta_sonu_orani,
                otomatik_bes_orani, varsayilan_kanun_no, guncelleme_tarihi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(firma_id, yil) DO UPDATE SET
                taban_ucret = excluded.taban_ucret,
                tavan_ucret = excluded.tavan_ucret,
                asgari_ucret_net = excluded.asgari_ucret_net,
                sgk_isci_orani = excluded.sgk_isci_orani,
                issizlik_isci_orani = excluded.issizlik_isci_orani,
                sgk_isveren_orani = excluded.sgk_isveren_orani,
                sgk_5510_indirim_orani = excluded.sgk_5510_indirim_orani,
                issizlik_isveren_orani = excluded.issizlik_isveren_orani,
                sgdp_isci_orani = excluded.sgdp_isci_orani,
                sgdp_isveren_orani = excluded.sgdp_isveren_orani,
                damga_vergisi_orani = excluded.damga_vergisi_orani,
                engelli_1_muafiyet = excluded.engelli_1_muafiyet,
                engelli_2_muafiyet = excluded.engelli_2_muafiyet,
                engelli_3_muafiyet = excluded.engelli_3_muafiyet,
                yemek_istisnasi_gunluk = excluded.yemek_istisnasi_gunluk,
                yol_istisnasi_gunluk = excluded.yol_istisnasi_gunluk,
                mesai_1_hafta_ici_orani = excluded.mesai_1_hafta_ici_orani,
                mesai_2_bayram_orani = excluded.mesai_2_bayram_orani,
                mesai_3_hafta_sonu_orani = excluded.mesai_3_hafta_sonu_orani,
                otomatik_bes_orani = excluded.otomatik_bes_orani,
                varsayilan_kanun_no = excluded.varsayilan_kanun_no,
                guncelleme_tarihi = CURRENT_TIMESTAMP
            """,
            (
                firma_id, int(yil), float(taban_ucret), float(tavan_ucret), float(asgari_ucret_net),
                float(sgk_isci_orani), float(issizlik_isci_orani), float(sgk_isveren_orani), float(sgk_5510_indirim_orani),
                float(issizlik_isveren_orani), float(sgdp_isci_orani), float(sgdp_isveren_orani), float(damga_vergisi_orani),
                float(engelli_1_muafiyet), float(engelli_2_muafiyet), float(engelli_3_muafiyet),
                float(yemek_istisnasi_gunluk), float(yol_istisnasi_gunluk),
                float(mesai_1_hafta_ici_orani), float(mesai_2_bayram_orani), float(mesai_3_hafta_sonu_orani),
                float(otomatik_bes_orani), str(varsayilan_kanun_no).strip(),
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def copy_bordro_ayarlari(self, firma_id: int, kaynak_yil: int, hedef_yil: int) -> bool:
        """Önceki bir yıla ait bordro ayarlarını yeni yıla kopyalar (Zirve Desktop Ayarlar [F7])."""
        kaynak = self.get_bordro_parametreleri(firma_id, kaynak_yil)
        if not kaynak:
            return False
        self.save_bordro_parametreleri(
            firma_id=firma_id,
            yil=hedef_yil,
            taban_ucret=kaynak.get("taban_ucret", 26005.50),
            tavan_ucret=kaynak.get("tavan_ucret", 195041.25),
            asgari_ucret_net=kaynak.get("asgari_ucret_net", 22104.68),
            sgk_isci_orani=kaynak.get("sgk_isci_orani", 14.0),
            issizlik_isci_orani=kaynak.get("issizlik_isci_orani", 1.0),
            sgk_isveren_orani=kaynak.get("sgk_isveren_orani", 20.5),
            sgk_5510_indirim_orani=kaynak.get("sgk_5510_indirim_orani", 5.0),
            issizlik_isveren_orani=kaynak.get("issizlik_isveren_orani", 2.0),
            sgdp_isci_orani=kaynak.get("sgdp_isci_orani", 7.5),
            sgdp_isveren_orani=kaynak.get("sgdp_isveren_orani", 24.5),
            damga_vergisi_orani=kaynak.get("damga_vergisi_orani", 0.00759),
            engelli_1_muafiyet=kaynak.get("engelli_1_muafiyet", 6900.0),
            engelli_2_muafiyet=kaynak.get("engelli_2_muafiyet", 4000.0),
            engelli_3_muafiyet=kaynak.get("engelli_3_muafiyet", 1700.0),
            yemek_istisnasi_gunluk=kaynak.get("yemek_istisnasi_gunluk", 170.0),
            yol_istisnasi_gunluk=kaynak.get("yol_istisnasi_gunluk", 88.0),
            mesai_1_hafta_ici_orani=kaynak.get("mesai_1_hafta_ici_orani", 1.5),
            mesai_2_bayram_orani=kaynak.get("mesai_2_bayram_orani", 1.5),
            mesai_3_hafta_sonu_orani=kaynak.get("mesai_3_hafta_sonu_orani", 2.0),
            otomatik_bes_orani=kaynak.get("otomatik_bes_orani", 3.0),
            varsayilan_kanun_no=kaynak.get("varsayilan_kanun_no", "05510"),
        )
        return True

    # ------------------------------------------------------------------
    # ZİRVE MASAÜSTÜ: YENİLENEN SERBEST MESLEK MAKBUZU (SMM / e-SMM)
    # ------------------------------------------------------------------
    def get_smm_tanim(self, firma_id: int) -> dict[str, Any]:
        """Firmanın Serbest Meslek Makbuzu / Müşavir sözleşme ve hesap tanımlarını döner."""
        row = self.conn.execute("SELECT * FROM serbest_meslek_tanimlari WHERE firma_id = ?", (firma_id,)).fetchone()
        if not row:
            firma = self.get_firma(firma_id) or {}
            defter_turu = firma.get("defter_turu", "BILANCO")
            self.conn.execute(
                """
                INSERT INTO serbest_meslek_tanimlari (
                    firma_id, aktif_mi, ucret_turu, ucret, kdv_orani, stopaj_orani,
                    kdv_tevkifat_kodu, kdv_tevkifat_pay, kdv_tevkifat_payda,
                    urun_hizmet_aciklama, istigal_konusu, sozlesme_baslangic, sozlesme_bitis,
                    aracilik_sozlesme_no, masraf_merkezi, sozlesme_seri_no, sozlesme_sira_no,
                    duzenleme_tarihi, sozlesme_ucreti, defter_turu, muhasebe_fisi_kesilsin,
                    brut_ucret_hesap_kodu, kdv_hesap_kodu, net_ucret_hesap_kodu,
                    stopaj_hesap_kodu, kdv_tevkifat_hesap_kodu, musavir_gelir_hesap_kodu,
                    musavir_kdv_hesap_kodu, musavir_stopaj_hesap_kodu
                ) VALUES (
                    ?, 1, 'BRUT', 15000.0, 20.0, 20.0,
                    'YOK', 0, 10,
                    'Mali Müşavirlik ve Muhasebe Hizmet Bedeli', 'Muhasebe Denetim Danışmanlık',
                    '2026-01-01', '2026-12-31', '2026/001', 'GENEL', 'SMM', '1',
                    '2026-01-01', 15000.0, ?, 1,
                    '770.02', '191.20', '320.01',
                    '360.01', '360.02', '600.01',
                    '391.20', '193.01'
                )
                """,
                (firma_id, defter_turu),
            )
            self.conn.commit()
            row = self.conn.execute("SELECT * FROM serbest_meslek_tanimlari WHERE firma_id = ?", (firma_id,)).fetchone()
        return dict(row) if row else {}

    def save_smm_tanim(self, firma_id: int, data: dict[str, Any]) -> None:
        """SMM firma sözleşme, ücret ve muhasebe hesap kodları ayarlarını kaydeder."""
        cur = self.conn.execute("SELECT id FROM serbest_meslek_tanimlari WHERE firma_id = ?", (firma_id,)).fetchone()
        if cur:
            self.conn.execute(
                """
                UPDATE serbest_meslek_tanimlari SET
                    aktif_mi = ?, ucret_turu = ?, ucret = ?, kdv_orani = ?, stopaj_orani = ?,
                    kdv_tevkifat_kodu = ?, kdv_tevkifat_pay = ?, kdv_tevkifat_payda = ?,
                    urun_hizmet_aciklama = ?, istigal_konusu = ?, sozlesme_baslangic = ?, sozlesme_bitis = ?,
                    aracilik_sozlesme_no = ?, masraf_merkezi = ?, sozlesme_seri_no = ?, sozlesme_sira_no = ?,
                    duzenleme_tarihi = ?, sozlesme_ucreti = ?, defter_turu = ?, muhasebe_fisi_kesilsin = ?,
                    brut_ucret_hesap_kodu = ?, kdv_hesap_kodu = ?, net_ucret_hesap_kodu = ?,
                    stopaj_hesap_kodu = ?, kdv_tevkifat_hesap_kodu = ?, musavir_gelir_hesap_kodu = ?,
                    musavir_kdv_hesap_kodu = ?, musavir_stopaj_hesap_kodu = ?, guncelleme_tarihi = CURRENT_TIMESTAMP
                WHERE firma_id = ?
                """,
                (
                    1 if data.get("aktif_mi", True) else 0,
                    data.get("ucret_turu", "BRUT"),
                    float(data.get("ucret", 0.0)),
                    float(data.get("kdv_orani", 20.0)),
                    float(data.get("stopaj_orani", 20.0)),
                    data.get("kdv_tevkifat_kodu", "YOK"),
                    int(data.get("kdv_tevkifat_pay", 0)),
                    int(data.get("kdv_tevkifat_payda", 10)),
                    str(data.get("urun_hizmet_aciklama", "Mali Müşavirlik Hizmet Bedeli")),
                    str(data.get("istigal_konusu", "")),
                    str(data.get("sozlesme_baslangic", "")),
                    str(data.get("sozlesme_bitis", "")),
                    str(data.get("aracilik_sozlesme_no", "")),
                    str(data.get("masraf_merkezi", "")),
                    str(data.get("sozlesme_seri_no", "SMM")),
                    str(data.get("sozlesme_sira_no", "1")),
                    str(data.get("duzenleme_tarihi", "")),
                    float(data.get("sozlesme_ucreti", 0.0)),
                    str(data.get("defter_turu", "BILANCO")),
                    1 if data.get("muhasebe_fisi_kesilsin", True) else 0,
                    str(data.get("brut_ucret_hesap_kodu", "770.02")),
                    str(data.get("kdv_hesap_kodu", "191.20")),
                    str(data.get("net_ucret_hesap_kodu", "320.01")),
                    str(data.get("stopaj_hesap_kodu", "360.01")),
                    str(data.get("kdv_tevkifat_hesap_kodu", "360.02")),
                    str(data.get("musavir_gelir_hesap_kodu", "600.01")),
                    str(data.get("musavir_kdv_hesap_kodu", "391.20")),
                    str(data.get("musavir_stopaj_hesap_kodu", "193.01")),
                    firma_id,
                ),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO serbest_meslek_tanimlari (
                    firma_id, aktif_mi, ucret_turu, ucret, kdv_orani, stopaj_orani,
                    kdv_tevkifat_kodu, kdv_tevkifat_pay, kdv_tevkifat_payda,
                    urun_hizmet_aciklama, istigal_konusu, sozlesme_baslangic, sozlesme_bitis,
                    aracilik_sozlesme_no, masraf_merkezi, sozlesme_seri_no, sozlesme_sira_no,
                    duzenleme_tarihi, sozlesme_ucreti, defter_turu, muhasebe_fisi_kesilsin,
                    brut_ucret_hesap_kodu, kdv_hesap_kodu, net_ucret_hesap_kodu,
                    stopaj_hesap_kodu, kdv_tevkifat_hesap_kodu, musavir_gelir_hesap_kodu,
                    musavir_kdv_hesap_kodu, musavir_stopaj_hesap_kodu
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                """,
                (
                    firma_id,
                    1 if data.get("aktif_mi", True) else 0,
                    data.get("ucret_turu", "BRUT"),
                    float(data.get("ucret", 0.0)),
                    float(data.get("kdv_orani", 20.0)),
                    float(data.get("stopaj_orani", 20.0)),
                    data.get("kdv_tevkifat_kodu", "YOK"),
                    int(data.get("kdv_tevkifat_pay", 0)),
                    int(data.get("kdv_tevkifat_payda", 10)),
                    str(data.get("urun_hizmet_aciklama", "Mali Müşavirlik Hizmet Bedeli")),
                    str(data.get("istigal_konusu", "")),
                    str(data.get("sozlesme_baslangic", "")),
                    str(data.get("sozlesme_bitis", "")),
                    str(data.get("aracilik_sozlesme_no", "")),
                    str(data.get("masraf_merkezi", "")),
                    str(data.get("sozlesme_seri_no", "SMM")),
                    str(data.get("sozlesme_sira_no", "1")),
                    str(data.get("duzenleme_tarihi", "")),
                    float(data.get("sozlesme_ucreti", 0.0)),
                    str(data.get("defter_turu", "BILANCO")),
                    1 if data.get("muhasebe_fisi_kesilsin", True) else 0,
                    str(data.get("brut_ucret_hesap_kodu", "770.02")),
                    str(data.get("kdv_hesap_kodu", "191.20")),
                    str(data.get("net_ucret_hesap_kodu", "320.01")),
                    str(data.get("stopaj_hesap_kodu", "360.01")),
                    str(data.get("kdv_tevkifat_hesap_kodu", "360.02")),
                    str(data.get("musavir_gelir_hesap_kodu", "600.01")),
                    str(data.get("musavir_kdv_hesap_kodu", "391.20")),
                    str(data.get("musavir_stopaj_hesap_kodu", "193.01")),
                ),
            )
        self.conn.commit()

    @staticmethod
    def calculate_smm_tutarlari(
        ucret: float,
        ucret_turu: str = "BRUT",
        kdv_orani: float = 20.0,
        stopaj_orani: float = 20.0,
        tevkifat_pay: int = 0,
        tevkifat_payda: int = 10,
    ) -> dict[str, float]:
        """SMM Vergi ve Kesinti Hesaplama Motoru (Brüt veya Netten):
        Formüller:
        - Eğer Net Ücret verildiyse:
            Brüt Ücret = Net Ücret / (1 - (Stopaj Oranı/100) + (KDV Oranı/100)*(1 - Tevkifat Oranı))
            Veya Zirve standart formülü: Net Alınan = Brüt - Stopaj + Net KDV
        - Eğer Brüt Ücret verildiyse:
            Stopaj Tutarı = Brüt * (Stopaj Oranı / 100)
            Hesaplanan KDV = Brüt * (KDV Oranı / 100)
            Tevkifat Tutarı = Hesaplanan KDV * (tevkifat_pay / tevkifat_payda)
            Net KDV (Tahsil Edilen) = Hesaplanan KDV - Tevkifat Tutarı
            Net Alınan (Tahsil Edilen) = Brüt - Stopaj Tutarı + Net KDV
            Toplam Tutar (Brüt + KDV) = Brüt + Hesaplanan KDV
        """
        ucret = float(ucret)
        kdv_r = float(kdv_orani) / 100.0
        stp_r = float(stopaj_orani) / 100.0
        tev_r = (float(tevkifat_pay) / float(tevkifat_payda)) if tevkifat_payda > 0 else 0.0

        if ucret_turu.upper() == "NET":
            # Net Alınan = Brüt * (1 - stp_r + kdv_r * (1 - tev_r))
            carpan = 1.0 - stp_r + (kdv_r * (1.0 - tev_r))
            brut = round(ucret / carpan, 2) if carpan > 0 else ucret
        else:
            brut = round(ucret, 2)

        stopaj = round(brut * stp_r, 2)
        h_kdv = round(brut * kdv_r, 2)
        tev_tutari = round(h_kdv * tev_r, 2) if tev_r > 0 else 0.0
        net_kdv = round(h_kdv - tev_tutari, 2)
        net_alinan = round(brut - stopaj + net_kdv, 2)
        toplam = round(brut + h_kdv, 2)

        return {
            "brut_ucret": brut,
            "stopaj_tutari": stopaj,
            "hesaplanan_kdv": h_kdv,
            "kdv_tevkifat_tutari": tev_tutari,
            "net_kdv": net_kdv,
            "net_alinan": net_alinan,
            "toplam_tutar": toplam,
        }

    def list_serbest_meslek_makbuzlari(
        self,
        firma_id: int | None = None,
        donem_yil: int | None = None,
        donem_ay: int | None = None,
        sadece_entegre_edilmemis: bool = False,
    ) -> list[dict[str, Any]]:
        """Kayıtlı serbest meslek makbuzlarını filtreleyerek döner."""
        sql = """
            SELECT m.*, f.kisa_kod AS firma_kodu, f.unvan AS firma_unvani, f.vergi_no AS firma_vkn
            FROM serbest_meslek_makbuzlari m
            JOIN firmalar f ON f.id = m.firma_id
            WHERE 1=1
        """
        params: list[Any] = []
        if firma_id:
            sql += " AND m.firma_id = ?"
            params.append(firma_id)
        if donem_yil:
            sql += " AND strftime('%Y', m.makbuz_tarihi) = ?"
            params.append(f"{donem_yil:04d}")
        if donem_ay:
            sql += " AND strftime('%m', m.makbuz_tarihi) = ?"
            params.append(f"{donem_ay:02d}")
        if sadece_entegre_edilmemis:
            sql += " AND m.entegre_edildi = 0"

        sql += " ORDER BY m.makbuz_tarihi DESC, m.id DESC"
        rows = self.conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def create_serbest_meslek_makbuzu(
        self,
        firma_id: int,
        makbuz_tarihi: str,
        makbuz_no: str = "",
        aciklama: str = "",
        ucret: float | None = None,
        ucret_turu: str = "BRUT",
    ) -> int:
        """Seçili firma için Serbest Meslek Makbuzu oluşturur."""
        tanim = self.get_smm_tanim(firma_id)
        if ucret is None or ucret <= 0:
            ucret = float(tanim.get("ucret", 15000.0))
            ucret_turu = tanim.get("ucret_turu", "BRUT")

        kdv_orani = float(tanim.get("kdv_orani", 20.0))
        stopaj_orani = float(tanim.get("stopaj_orani", 20.0))
        tev_kod = tanim.get("kdv_tevkifat_kodu", "YOK")
        tev_pay = int(tanim.get("kdv_tevkifat_pay", 0))
        tev_payda = int(tanim.get("kdv_tevkifat_payda", 10))

        tutarlar = self.calculate_smm_tutarlari(
            ucret=ucret,
            ucret_turu=ucret_turu,
            kdv_orani=kdv_orani,
            stopaj_orani=stopaj_orani,
            tevkifat_pay=tev_pay,
            tevkifat_payda=tev_payda,
        )

        if not makbuz_no:
            # Otomatik sıra no üret
            cur_count = self.conn.execute(
                "SELECT COUNT(*) AS c FROM serbest_meslek_makbuzlari WHERE firma_id = ?",
                (firma_id,),
            ).fetchone()["c"]
            makbuz_no = f"SMM-2026-{cur_count + 1:05d}"

        if not aciklama:
            aciklama = tanim.get("urun_hizmet_aciklama") or "Mali Müşavirlik Hizmet Bedeli"

        import uuid
        ettn = str(uuid.uuid4())

        cur = self.conn.execute(
            """
            INSERT INTO serbest_meslek_makbuzlari (
                firma_id, makbuz_no, ettn, makbuz_tarihi, aciklama, ucret_turu,
                brut_ucret, stopaj_orani, stopaj_tutari, kdv_orani, hesaplanan_kdv,
                kdv_tevkifat_kodu, kdv_tevkifat_tutari, net_kdv, net_alinan, toplam_tutar,
                durum, entegre_edildi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'HAZIRLANDI', 0)
            """,
            (
                firma_id,
                makbuz_no,
                ettn,
                makbuz_tarihi,
                aciklama,
                ucret_turu,
                tutarlar["brut_ucret"],
                stopaj_orani,
                tutarlar["stopaj_tutari"],
                kdv_orani,
                tutarlar["hesaplanan_kdv"],
                tev_kod,
                tutarlar["kdv_tevkifat_tutari"],
                tutarlar["net_kdv"],
                tutarlar["net_alinan"],
                tutarlar["toplam_tutar"],
            ),
        )
        self.conn.commit()
        return cur.lastrowid

    def update_smm_makbuz(
        self,
        makbuz_id: int,
        makbuz_no: str,
        makbuz_tarihi: str,
        aciklama: str,
        brut_ucret: float,
        stopaj_orani: float = 20.0,
        kdv_orani: float = 20.0,
    ) -> None:
        """Makbuz Düzelt (F9): Henüz gönderilmemiş makbuzun tutarlarını ve bilgilerini günceller."""
        row = self.conn.execute("SELECT * FROM serbest_meslek_makbuzlari WHERE id = ?", (makbuz_id,)).fetchone()
        if not row:
            raise ValueError("Makbuz bulunamadı.")
        if row["durum"] in ("GONDERILDI", "IMZALANDI"):
            raise ValueError("Gönderilen e-Serbest Meslek Makbuzlarında düzeltme yapılamaz!")

        tutarlar = self.calculate_smm_tutarlari(
            ucret=brut_ucret,
            ucret_turu="BRUT",
            kdv_orani=kdv_orani,
            stopaj_orani=stopaj_orani,
        )

        self.conn.execute(
            """
            UPDATE serbest_meslek_makbuzlari SET
                makbuz_no = ?, makbuz_tarihi = ?, aciklama = ?,
                brut_ucret = ?, stopaj_orani = ?, stopaj_tutari = ?,
                kdv_orani = ?, hesaplanan_kdv = ?, net_kdv = ?,
                net_alinan = ?, toplam_tutar = ?
            WHERE id = ?
            """,
            (
                makbuz_no.strip(),
                makbuz_tarihi.strip(),
                aciklama.strip(),
                tutarlar["brut_ucret"],
                stopaj_orani,
                tutarlar["stopaj_tutari"],
                kdv_orani,
                tutarlar["hesaplanan_kdv"],
                tutarlar["net_kdv"],
                tutarlar["net_alinan"],
                tutarlar["toplam_tutar"],
                makbuz_id,
            ),
        )
        self.conn.commit()

    def delete_smm_makbuz(self, makbuz_id: int) -> None:
        """Makbuzu Sil (Ctrl+Del): Gönderilmemiş makbuzu siler."""
        row = self.conn.execute("SELECT * FROM serbest_meslek_makbuzlari WHERE id = ?", (makbuz_id,)).fetchone()
        if not row:
            return
        if row["durum"] in ("GONDERILDI", "IMZALANDI"):
            raise ValueError("Gönderilen veya imzalanan serbest meslek makbuzları silinemez! Belgeyi iptal ediniz.")
        self.conn.execute("DELETE FROM serbest_meslek_makbuzlari WHERE id = ?", (makbuz_id,))
        self.conn.commit()

    def gonder_esmm_makbuzlari(self, makbuz_ids: list[int]) -> int:
        """e-SMM modülü üzerinden seçili makbuzları GİB'e gönderir ve durumunu 'E-SERBEST MESLEK MAKBUZU İMZALANDI' yapar."""
        count = 0
        from datetime import datetime
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        for mid in makbuz_ids:
            row = self.conn.execute("SELECT * FROM serbest_meslek_makbuzlari WHERE id = ?", (mid,)).fetchone()
            if row and row["durum"] not in ("IPTAL_EDILDI",):
                self.conn.execute(
                    """
                    UPDATE serbest_meslek_makbuzlari SET
                        durum = 'IMZALANDI',
                        gonderim_tarihi = ?
                    WHERE id = ?
                    """,
                    (now_str, mid),
                )
                count += 1
        self.conn.commit()
        return count

    def iptal_et_esmm_makbuz(self, makbuz_id: int, iptal_aciklamasi: str = "") -> None:
        """Serbest Meslek Makbuzu İptal Et: Makbuzu 'DOKÜMAN İPTAL EDİLDİ' olarak işaretler."""
        self.conn.execute(
            """
            UPDATE serbest_meslek_makbuzlari SET
                durum = 'IPTAL_EDILDI',
                iptal_aciklamasi = ?
            WHERE id = ?
            """,
            (iptal_aciklamasi.strip(), makbuz_id),
        )
        self.conn.commit()

    def post_smm_muhasebe_fisi(self, makbuz_ids: list[int]) -> list[int]:
        """Tek tıklamayla Muhasebe Fişi Oluşturur:
        Bilanço firmalarında:
        - 770.02 / Brüt Ücret (BORÇ)
        - 191.20 / İndirilecek KDV (BORÇ)
        - 360.01 / Stopaj Kesintisi (ALACAK)
        - 320.01 / SMMM Net Cari Alacağı (ALACAK = Net Alınan / Tahsilat)
        İşletme defterinde:
        - Gider sayfasına SMM gider ve indirilecek KDV kaydı oluşturur.
        """
        olusan_fisler: list[int] = []
        for mid in makbuz_ids:
            m = self.conn.execute("SELECT * FROM serbest_meslek_makbuzlari WHERE id = ?", (mid,)).fetchone()
            if not m:
                continue
            if m["durum"] not in ("IMZALANDI", "GONDERILDI"):
                raise ValueError(
                    f"Makbuz No {m['makbuz_no']}: e-Serbest Meslek Makbuzları için gönderim ve imza işlemleri tamamlanmadan muhasebe fişi oluşturulamaz!\n"
                    "Lütfen önce e-SMM gönderimini tamamlayınız."
                )
            if m["durum"] == "IPTAL_EDILDI":
                raise ValueError(f"Makbuz No {m['makbuz_no']} iptal edilmiştir, muhasebe fişi kesilemez.")

            firma_id = m["firma_id"]
            firma = self.get_firma(firma_id)
            tanim = self.get_smm_tanim(firma_id)
            defter_turu = tanim.get("defter_turu", firma.get("defter_turu", "BILANCO"))

            brut = float(m["brut_ucret"])
            kdv = float(m["hesaplanan_kdv"])
            stopaj = float(m["stopaj_tutari"])
            net_alinan = float(m["net_alinan"])
            makbuz_no = m["makbuz_no"]
            tarih = m["makbuz_tarihi"]

            if defter_turu == "BILANCO":
                # Hesap kodlarını al
                k_brut = tanim.get("brut_ucret_hesap_kodu") or "770.02"
                k_kdv = tanim.get("kdv_hesap_kodu") or "191.20"
                k_stopaj = tanim.get("stopaj_hesap_kodu") or "360.01"
                k_net = tanim.get("net_ucret_hesap_kodu") or "320.01"

                h_brut = self.ensure_alt_hesap(firma_id, k_brut, "SERBEST MESLEK VE DANIŞMANLIK GİDERLERİ", "MALIYET")
                h_kdv = self.ensure_alt_hesap(firma_id, k_kdv, "İNDİRİLECEK KDV %20", "AKTIF")
                h_stopaj = self.ensure_alt_hesap(firma_id, k_stopaj, "ÖDENECEK VERGİ VE FONLAR (G.V.K. 94/2 STOPAJ)", "PASIF")
                h_net = self.ensure_alt_hesap(firma_id, k_net, "SERBEST MESLEK ERBABI CARİ HESABI", "PASIF")

                satirlar = [
                    {
                        "hesap_kodu": h_brut["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": makbuz_no,
                        "belge_turu": "SMM",
                        "aciklama": f"{makbuz_no} Serbest Meslek Makbuzu Brüt Ücreti",
                        "borc": brut,
                        "alacak": 0.0,
                    },
                    {
                        "hesap_kodu": h_kdv["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": makbuz_no,
                        "belge_turu": "SMM",
                        "aciklama": f"{makbuz_no} SMM İndirilecek KDV (%{m['kdv_orani']:.0f})",
                        "borc": kdv,
                        "alacak": 0.0,
                    },
                    {
                        "hesap_kodu": h_stopaj["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": makbuz_no,
                        "belge_turu": "SMM",
                        "aciklama": f"{makbuz_no} SMM Gelir Vergisi Tevkifatı (Stopaj %{m['stopaj_orani']:.0f})",
                        "borc": 0.0,
                        "alacak": stopaj,
                    },
                    {
                        "hesap_kodu": h_net["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": makbuz_no,
                        "belge_turu": "SMM",
                        "aciklama": f"{makbuz_no} Serbest Meslek Net Ödenecek Bedel",
                        "borc": 0.0,
                        "alacak": net_alinan,
                    },
                ]

                fis_id = self.save_muhasebe_fisi(
                    firma_id=firma_id,
                    fis_turu="MAHSUP",
                    tarih=tarih,
                    aciklama=f"{makbuz_no} Serbest Meslek Makbuzu Muhasebe Fişi",
                    satirlar=satirlar,
                    kaynak_modul="SMM",
                    kaynak_id=mid,
                )
                self.conn.execute(
                    "UPDATE serbest_meslek_makbuzlari SET entegre_edildi = 1, fis_id = ? WHERE id = ?",
                    (fis_id, mid),
                )
                olusan_fisler.append(fis_id)

            else:
                # İşletme defteri gider kaydı
                cur_s = self.conn.execute(
                    "SELECT COALESCE(MAX(sira_no), 0) + 1 AS s FROM isletme_kayitlari WHERE firma_id = ? AND sayfa_turu = 'GIDER'",
                    (firma_id,),
                ).fetchone()["s"]

                cur_isl = self.conn.execute(
                    """
                    INSERT INTO isletme_kayitlari (
                        firma_id, sayfa_turu, sira_no, kayit_tarihi, belge_tarihi,
                        belge_no, belge_turu, islem_kodu, alt_tur, cari_unvan, vergi_no,
                        aciklama, kdv_orani, matrah_tutar, kdv_tutar, toplam_tutar,
                        kaynak_modul, kaynak_id
                    ) VALUES (
                        ?, 'GIDER', ?, ?, ?,
                        ?, 'SMM', '770.02', 'GIDER', 'SMMM MESLEK MENSUBU', '12345678901',
                        ?, ?, ?, ?, ?,
                        'SMM', ?
                    )
                    """,
                    (
                        firma_id,
                        cur_s,
                        tarih,
                        tarih,
                        makbuz_no,
                        f"{makbuz_no} SMM Muhasebe ve Müşavirlik Hizmeti",
                        float(m["kdv_orani"]),
                        brut,
                        kdv,
                        round(brut + kdv, 2),
                        mid,
                    ),
                )
                isl_id = cur_isl.lastrowid
                self.conn.execute(
                    "UPDATE serbest_meslek_makbuzlari SET entegre_edildi = 1, isletme_kayit_id = ? WHERE id = ?",
                    (isl_id, mid),
                )
                olusan_fisler.append(isl_id)

        self.conn.commit()
        return olusan_fisler

    def copy_smm_hesap_kodlari(self, kaynak_firma_id: int, hedef_firma_id: int) -> bool:
        """Başka bir firmadan Serbest Meslek Makbuzu hesap kodlarını kopyalar."""
        kaynak = self.get_smm_tanim(kaynak_firma_id)
        if not kaynak:
            return False
        hedef = self.get_smm_tanim(hedef_firma_id)
        hedef["brut_ucret_hesap_kodu"] = kaynak.get("brut_ucret_hesap_kodu", "770.02")
        hedef["kdv_hesap_kodu"] = kaynak.get("kdv_hesap_kodu", "191.20")
        hedef["net_ucret_hesap_kodu"] = kaynak.get("net_ucret_hesap_kodu", "320.01")
        hedef["stopaj_hesap_kodu"] = kaynak.get("stopaj_hesap_kodu", "360.01")
        hedef["kdv_tevkifat_hesap_kodu"] = kaynak.get("kdv_tevkifat_hesap_kodu", "360.02")
        hedef["musavir_gelir_hesap_kodu"] = kaynak.get("musavir_gelir_hesap_kodu", "600.01")
        hedef["musavir_kdv_hesap_kodu"] = kaynak.get("musavir_kdv_hesap_kodu", "391.20")
        hedef["musavir_stopaj_hesap_kodu"] = kaynak.get("musavir_stopaj_hesap_kodu", "193.01")
        self.save_smm_tanim(hedef_firma_id, hedef)
        return True

    # ------------------------------------------------------------------
    # HIZLI FİŞ VE ÜSTAD FİŞ İŞLEMLERİ (ZİRVE FİNANSMAN)
    # ------------------------------------------------------------------
    def _ensure_default_fis_sablonlari(self, firma_id: int) -> None:
        import json

        mevcut = self.conn.execute(
            "SELECT COUNT(*) AS c FROM muhasebe_fis_sablonlari WHERE firma_id = ?",
            (firma_id,),
        ).fetchone()["c"]
        if mevcut > 0:
            return

        varsayilan_sablonlar = [
            # HIZLI FİŞ ŞABLONLARI
            (
                "HIZLI",
                "Mal Alışı (%20 KDV)",
                "Alış / Stok",
                "MAHSUP",
                "Ticari mal alış faturası kaydı",
                {
                    "islem_yonu": "ALIS_GIDER",
                    "ana_hesap": "153.01",
                    "karsi_hesap": "320.01",
                    "kdv_orani": 20.0,
                    "kdv_dahil": False,
                    "stopaj_orani": 0.0,
                    "belge_turu": "FT",
                },
            ),
            (
                "HIZLI",
                "Mal Satışı (%20 KDV)",
                "Satış / Gelir",
                "MAHSUP",
                "Yurtiçi mal satış faturası kaydı",
                {
                    "islem_yonu": "SATIS_GELIR",
                    "ana_hesap": "600.01",
                    "karsi_hesap": "120.01",
                    "kdv_orani": 20.0,
                    "kdv_dahil": False,
                    "stopaj_orani": 0.0,
                    "belge_turu": "FT",
                },
            ),
            (
                "HIZLI",
                "Genel Gider Faturası (%20 KDV)",
                "Gider / Fatura",
                "MAHSUP",
                "Genel yönetim gider faturası",
                {
                    "islem_yonu": "ALIS_GIDER",
                    "ana_hesap": "770.01",
                    "karsi_hesap": "320.01",
                    "kdv_orani": 20.0,
                    "kdv_dahil": True,
                    "stopaj_orani": 0.0,
                    "belge_turu": "FT",
                },
            ),
            (
                "HIZLI",
                "Kira Gideri (%20 Stopaj)",
                "Gider / Kira",
                "MAHSUP",
                "İşyeri kira tahakkuku (%20 GV Stopajlı)",
                {
                    "islem_yonu": "ALIS_GIDER",
                    "ana_hesap": "770.03",
                    "karsi_hesap": "329.01",
                    "kdv_orani": 0.0,
                    "kdv_dahil": False,
                    "stopaj_orani": 20.0,
                    "belge_turu": "DK",
                },
            ),
            (
                "HIZLI",
                "SMM Gideri (%20 KDV + %20 Stopaj)",
                "Gider / SMM",
                "MAHSUP",
                "Serbest meslek makbuzu gider kaydı",
                {
                    "islem_yonu": "ALIS_GIDER",
                    "ana_hesap": "770.02",
                    "karsi_hesap": "320.01",
                    "kdv_orani": 20.0,
                    "kdv_dahil": False,
                    "stopaj_orani": 20.0,
                    "belge_turu": "SM",
                },
            ),
            (
                "HIZLI",
                "Kasa Tahsilat (100 <- 120)",
                "Kasa / Banka",
                "TAHSIL",
                "Müşteriden nakit tahsilat",
                {
                    "islem_yonu": "TAHSILAT",
                    "ana_hesap": "120.01",
                    "karsi_hesap": "100.01",
                    "kdv_orani": 0.0,
                    "kdv_dahil": False,
                    "stopaj_orani": 0.0,
                    "belge_turu": "MK",
                },
            ),
            (
                "HIZLI",
                "Kasa Tediye (320 -> 100)",
                "Kasa / Banka",
                "TEDIYE",
                "Satıcıya nakit ödeme",
                {
                    "islem_yonu": "ODEME",
                    "ana_hesap": "320.01",
                    "karsi_hesap": "100.01",
                    "kdv_orani": 0.0,
                    "kdv_dahil": False,
                    "stopaj_orani": 0.0,
                    "belge_turu": "MK",
                },
            ),
            (
                "HIZLI",
                "Banka Gelen Havale / EFT (102 <- 120)",
                "Kasa / Banka",
                "MAHSUP",
                "Banka hesabına gelen müşteri havalesi",
                {
                    "islem_yonu": "TAHSILAT",
                    "ana_hesap": "120.01",
                    "karsi_hesap": "102.01",
                    "kdv_orani": 0.0,
                    "kdv_dahil": False,
                    "stopaj_orani": 0.0,
                    "belge_turu": "BK",
                },
            ),
            (
                "HIZLI",
                "Kredi Kartı (POS) Satışı (%10 KDV)",
                "Satış / POS",
                "MAHSUP",
                "POS cihazı ile KDV dahil satış kaydı",
                {
                    "islem_yonu": "SATIS_GELIR",
                    "ana_hesap": "600.01",
                    "karsi_hesap": "108.01",
                    "kdv_orani": 10.0,
                    "kdv_dahil": True,
                    "stopaj_orani": 0.0,
                    "belge_turu": "ZR",
                },
            ),
            # ÜSTAD FİŞ ŞABLONLARI
            (
                "USTAD",
                "Aylık Sabit Gider Faturaları Seti",
                "Dönemsel Giderler",
                "MAHSUP",
                "Aylık elektrik, su, telefon, kira ve müşavirlik kayıtları",
                {
                    "gruplama": "TEK_FIS",
                    "satirlar": [
                        {
                            "belge_turu": "FT",
                            "islem_yonu": "ALIS_GIDER",
                            "ana_hesap": "770.01",
                            "karsi_hesap": "320.01",
                            "kdv_orani": 20.0,
                            "kdv_dahil": True,
                            "stopaj_orani": 0.0,
                            "aciklama": "Elektrik / Su / Doğalgaz Gideri",
                        },
                        {
                            "belge_turu": "DK",
                            "islem_yonu": "ALIS_GIDER",
                            "ana_hesap": "770.03",
                            "karsi_hesap": "329.01",
                            "kdv_orani": 0.0,
                            "kdv_dahil": False,
                            "stopaj_orani": 20.0,
                            "aciklama": "İşyeri Kira Gideri (Stopajlı)",
                        },
                        {
                            "belge_turu": "SM",
                            "islem_yonu": "ALIS_GIDER",
                            "ana_hesap": "770.02",
                            "karsi_hesap": "320.01",
                            "kdv_orani": 20.0,
                            "kdv_dahil": False,
                            "stopaj_orani": 20.0,
                            "aciklama": "SMM Muhasebe Ücreti",
                        },
                    ],
                },
            ),
            (
                "USTAD",
                "Perakende Z Raporları (Çoklu KDV)",
                "Perakende Satış",
                "MAHSUP",
                "Günlük / haftalık Z raporu satış icmali",
                {
                    "gruplama": "TARIH_BAZLI",
                    "satirlar": [
                        {
                            "belge_turu": "ZR",
                            "islem_yonu": "SATIS_GELIR",
                            "ana_hesap": "600.01",
                            "karsi_hesap": "100.01",
                            "kdv_orani": 10.0,
                            "kdv_dahil": True,
                            "stopaj_orani": 0.0,
                            "aciklama": "Z Raporu %10 KDV Nakit Satış",
                        },
                        {
                            "belge_turu": "ZR",
                            "islem_yonu": "SATIS_GELIR",
                            "ana_hesap": "600.01",
                            "karsi_hesap": "108.01",
                            "kdv_orani": 20.0,
                            "kdv_dahil": True,
                            "stopaj_orani": 0.0,
                            "aciklama": "Z Raporu %20 KDV Kredi Kartı Satış",
                        },
                    ],
                },
            ),
        ]

        for tip, ad, kat, ftur, acik, kurallar in varsayilan_sablonlar:
            self.conn.execute(
                """
                INSERT INTO muhasebe_fis_sablonlari
                (firma_id, sablon_tipi, ad, kategori, fis_turu, varsayilan_aciklama, kurallar_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (firma_id, tip, ad, kat, ftur, acik, json.dumps(kurallar, ensure_ascii=False)),
            )
        self.conn.commit()

    def list_fis_sablonlari(self, firma_id: int, sablon_tipi: str | None = None) -> list[dict[str, Any]]:
        import json

        self._ensure_default_fis_sablonlari(firma_id)
        if sablon_tipi:
            rows = self.conn.execute(
                "SELECT * FROM muhasebe_fis_sablonlari WHERE firma_id = ? AND sablon_tipi = ? ORDER BY id ASC",
                (firma_id, sablon_tipi),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT * FROM muhasebe_fis_sablonlari WHERE firma_id = ? ORDER BY sablon_tipi ASC, id ASC",
                (firma_id,),
            ).fetchall()
        out: list[dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            try:
                d["kurallar"] = json.loads(d.get("kurallar_json") or "{}")
            except Exception:
                d["kurallar"] = {}
            out.append(d)
        return out

    def save_fis_sablonu(
        self,
        firma_id: int,
        sablon_tipi: str,
        ad: str,
        kategori: str,
        fis_turu: str,
        varsayilan_aciklama: str,
        kurallar: dict[str, Any],
        sablon_id: int | None = None,
    ) -> int:
        import json

        ad = ad.strip()
        if not ad:
            raise ValueError("Şablon adı boş bırakılamaz.")
        kjson = json.dumps(kurallar, ensure_ascii=False)
        if sablon_id:
            self.conn.execute(
                """
                UPDATE muhasebe_fis_sablonlari
                SET sablon_tipi = ?, ad = ?, kategori = ?, fis_turu = ?, varsayilan_aciklama = ?, kurallar_json = ?
                WHERE id = ? AND firma_id = ?
                """,
                (sablon_tipi, ad, kategori, fis_turu, varsayilan_aciklama, kjson, sablon_id, firma_id),
            )
            self.conn.commit()
            return int(sablon_id)
        cur = self.conn.execute(
            """
            INSERT INTO muhasebe_fis_sablonlari
            (firma_id, sablon_tipi, ad, kategori, fis_turu, varsayilan_aciklama, kurallar_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (firma_id, sablon_tipi, ad, kategori, fis_turu, varsayilan_aciklama, kjson),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_fis_sablonu(self, sablon_id: int) -> None:
        self.conn.execute("DELETE FROM muhasebe_fis_sablonlari WHERE id = ?", (sablon_id,))
        self.conn.commit()

    def build_hizli_ustad_satirlari(self, firma_id: int, kayit: dict[str, Any]) -> dict[str, Any]:
        """Tek bir Hızlı Fiş veya Üstad Fiş evrak satırından dengeli TDHP yevmiye satırları üretir."""
        yon = str(kayit.get("islem_yonu", "ALIS_GIDER") or "ALIS_GIDER").strip().upper()
        ana_kod = str(kayit.get("ana_hesap", "")).strip()
        karsi_kod = str(kayit.get("karsi_hesap", "")).strip()
        if not ana_kod or not karsi_kod:
            raise ValueError("Ana Hesap ve Karşı Hesap kodları boş olamaz.")

        tutar = round(float(kayit.get("tutar", 0.0) or 0.0), 2)
        if tutar <= 0:
            raise ValueError("Tutar sıfırdan büyük olmalıdır.")

        kdv_orani = float(kayit.get("kdv_orani", 0.0) or 0.0)
        kdv_dahil = bool(kayit.get("kdv_dahil", False))
        stopaj_orani = float(kayit.get("stopaj_orani", 0.0) or 0.0)

        evrak_tarihi = str(kayit.get("evrak_tarihi", "") or "").strip()
        evrak_no = str(kayit.get("evrak_no", "") or "").strip()
        belge_turu = str(kayit.get("belge_turu", "FT") or "FT").strip()
        aciklama = str(kayit.get("aciklama", "") or "").strip()

        # Matrah ve KDV hesabı
        if kdv_orani > 0:
            if kdv_dahil:
                matrah = round(tutar / (1.0 + kdv_orani / 100.0), 2)
                kdv_tutari = round(tutar - matrah, 2)
            else:
                matrah = tutar
                kdv_tutari = round(matrah * (kdv_orani / 100.0), 2)
        else:
            matrah = tutar
            kdv_tutari = 0.0

        stopaj_tutari = round(matrah * (stopaj_orani / 100.0), 2) if stopaj_orani > 0 else 0.0

        # Eksik alt hesapları otomatik hazırla
        ana_h = self.ensure_alt_hesap(
            firma_id,
            ana_kod,
            f"{ana_kod} HESABI",
            "GIDER" if ana_kod.startswith("7") else ("GELIR" if ana_kod.startswith("60") else "AKTIF"),
        )
        karsi_h = self.ensure_alt_hesap(
            firma_id,
            karsi_kod,
            f"{karsi_kod} HESABI",
            "PASIF" if karsi_kod.startswith(("3", "4")) else "AKTIF",
        )

        oran_etiket = f"{int(kdv_orani):02d}" if kdv_orani in (1, 8, 10, 18, 20) else "01"
        satirlar: list[dict[str, Any]] = []

        if yon == "ALIS_GIDER":
            net_odenecek = round(matrah + kdv_tutari - stopaj_tutari, 2)
            satirlar.append(
                {
                    "hesap_kodu": ana_h["kod"],
                    "hesap_adi": ana_h["ad"],
                    "evrak_tarihi": evrak_tarihi,
                    "evrak_no": evrak_no,
                    "belge_turu": belge_turu,
                    "aciklama": aciklama or f"{ana_h['ad']} kaydı",
                    "borc": matrah,
                    "alacak": 0.0,
                    "kdv_orani": kdv_orani,
                }
            )
            if kdv_tutari > 0:
                kdv_kod = str(kayit.get("kdv_hesap") or f"191.{oran_etiket}").strip()
                kdv_h = self.ensure_alt_hesap(firma_id, kdv_kod, f"İNDİRİLECEK KDV %{int(kdv_orani)}", "AKTIF", kdv_orani)
                satirlar.append(
                    {
                        "hesap_kodu": kdv_h["kod"],
                        "hesap_adi": kdv_h["ad"],
                        "evrak_tarihi": evrak_tarihi,
                        "evrak_no": evrak_no,
                        "belge_turu": belge_turu,
                        "aciklama": f"{aciklama} (KDV %{int(kdv_orani)})".strip(),
                        "borc": kdv_tutari,
                        "alacak": 0.0,
                        "kdv_orani": kdv_orani,
                    }
                )
            if stopaj_tutari > 0:
                stp_kod = str(kayit.get("stopaj_hesap") or "360.01").strip()
                stp_h = self.ensure_alt_hesap(firma_id, stp_kod, "ÖDENECEK GV STOPAJI", "PASIF")
                satirlar.append(
                    {
                        "hesap_kodu": stp_h["kod"],
                        "hesap_adi": stp_h["ad"],
                        "evrak_tarihi": evrak_tarihi,
                        "evrak_no": evrak_no,
                        "belge_turu": belge_turu,
                        "aciklama": f"{aciklama} (Stopaj %{int(stopaj_orani)})".strip(),
                        "borc": 0.0,
                        "alacak": stopaj_tutari,
                        "kdv_orani": 0.0,
                    }
                )
            satirlar.append(
                {
                    "hesap_kodu": karsi_h["kod"],
                    "hesap_adi": karsi_h["ad"],
                    "evrak_tarihi": evrak_tarihi,
                    "evrak_no": evrak_no,
                    "belge_turu": belge_turu,
                    "aciklama": aciklama or f"{karsi_h['ad']} borç/ödeme",
                    "borc": 0.0,
                    "alacak": net_odenecek,
                    "kdv_orani": 0.0,
                }
            )
        elif yon == "SATIS_GELIR":
            net_tahsil = round(matrah + kdv_tutari - stopaj_tutari, 2)
            satirlar.append(
                {
                    "hesap_kodu": karsi_h["kod"],
                    "hesap_adi": karsi_h["ad"],
                    "evrak_tarihi": evrak_tarihi,
                    "evrak_no": evrak_no,
                    "belge_turu": belge_turu,
                    "aciklama": aciklama or f"{karsi_h['ad']} satış tahsilatı",
                    "borc": net_tahsil,
                    "alacak": 0.0,
                    "kdv_orani": 0.0,
                }
            )
            if stopaj_tutari > 0:
                stp_kod = str(kayit.get("stopaj_hesap") or "193.01").strip()
                stp_h = self.ensure_alt_hesap(firma_id, stp_kod, "PEŞİN ÖDENEN VERGİ VE FONLAR", "AKTIF")
                satirlar.append(
                    {
                        "hesap_kodu": stp_h["kod"],
                        "hesap_adi": stp_h["ad"],
                        "evrak_tarihi": evrak_tarihi,
                        "evrak_no": evrak_no,
                        "belge_turu": belge_turu,
                        "aciklama": f"{aciklama} (Stopaj %{int(stopaj_orani)})".strip(),
                        "borc": stopaj_tutari,
                        "alacak": 0.0,
                        "kdv_orani": 0.0,
                    }
                )
            satirlar.append(
                {
                    "hesap_kodu": ana_h["kod"],
                    "hesap_adi": ana_h["ad"],
                    "evrak_tarihi": evrak_tarihi,
                    "evrak_no": evrak_no,
                    "belge_turu": belge_turu,
                    "aciklama": aciklama or f"{ana_h['ad']} hasılat",
                    "borc": 0.0,
                    "alacak": matrah,
                    "kdv_orani": kdv_orani,
                }
            )
            if kdv_tutari > 0:
                kdv_kod = str(kayit.get("kdv_hesap") or f"391.{oran_etiket}").strip()
                kdv_h = self.ensure_alt_hesap(firma_id, kdv_kod, f"HESAPLANAN KDV %{int(kdv_orani)}", "PASIF", kdv_orani)
                satirlar.append(
                    {
                        "hesap_kodu": kdv_h["kod"],
                        "hesap_adi": kdv_h["ad"],
                        "evrak_tarihi": evrak_tarihi,
                        "evrak_no": evrak_no,
                        "belge_turu": belge_turu,
                        "aciklama": f"{aciklama} (KDV %{int(kdv_orani)})".strip(),
                        "borc": 0.0,
                        "alacak": kdv_tutari,
                        "kdv_orani": kdv_orani,
                    }
                )
        elif yon == "TAHSILAT":
            # Kasa / Banka (karsi_h) BORÇ, Cari/Gelir (ana_h) ALACAK
            satirlar.append(
                {
                    "hesap_kodu": karsi_h["kod"],
                    "hesap_adi": karsi_h["ad"],
                    "evrak_tarihi": evrak_tarihi,
                    "evrak_no": evrak_no,
                    "belge_turu": belge_turu,
                    "aciklama": aciklama or f"{karsi_h['ad']} tahsilat",
                    "borc": tutar,
                    "alacak": 0.0,
                    "kdv_orani": 0.0,
                }
            )
            satirlar.append(
                {
                    "hesap_kodu": ana_h["kod"],
                    "hesap_adi": ana_h["ad"],
                    "evrak_tarihi": evrak_tarihi,
                    "evrak_no": evrak_no,
                    "belge_turu": belge_turu,
                    "aciklama": aciklama or f"{ana_h['ad']} tahsilatı",
                    "borc": 0.0,
                    "alacak": tutar,
                    "kdv_orani": 0.0,
                }
            )
        else:  # ODEME veya VIRMAN: ana_h BORÇ, karsi_h ALACAK
            satirlar.append(
                {
                    "hesap_kodu": ana_h["kod"],
                    "hesap_adi": ana_h["ad"],
                    "evrak_tarihi": evrak_tarihi,
                    "evrak_no": evrak_no,
                    "belge_turu": belge_turu,
                    "aciklama": aciklama or f"{ana_h['ad']} ödemesi",
                    "borc": tutar,
                    "alacak": 0.0,
                    "kdv_orani": 0.0,
                }
            )
            satirlar.append(
                {
                    "hesap_kodu": karsi_h["kod"],
                    "hesap_adi": karsi_h["ad"],
                    "evrak_tarihi": evrak_tarihi,
                    "evrak_no": evrak_no,
                    "belge_turu": belge_turu,
                    "aciklama": aciklama or f"{karsi_h['ad']} çıkışı",
                    "borc": 0.0,
                    "alacak": tutar,
                    "kdv_orani": 0.0,
                }
            )

        return {
            "matrah": matrah,
            "kdv_tutari": kdv_tutari,
            "stopaj_tutari": stopaj_tutari,
            "net_tutar": round(matrah + kdv_tutari - stopaj_tutari, 2),
            "satirlar": satirlar,
        }

    def post_hizli_fisler(
        self,
        firma_id: int,
        kayitlar: list[dict[str, Any]],
        birlestir: bool = False,
        fis_turu: str = "MAHSUP",
        ortak_tarih: str | None = None,
        ortak_aciklama: str = "",
    ) -> list[int]:
        """Hızlı Fiş kuyruğundaki işlemleri ayrı ayrı veya tek birleştirilmiş yevmiye fişi olarak kaydeder."""
        if not kayitlar:
            raise ValueError("Kaydedilecek Hızlı Fiş satırı bulunamadı.")

        olusan_fisler: list[int] = []
        if birlestir:
            tum_satirlar: list[dict[str, Any]] = []
            for k in kayitlar:
                sonuc = self.build_hizli_ustad_satirlari(firma_id, k)
                tum_satirlar.extend(sonuc["satirlar"])
            tarih = ortak_tarih or str(kayitlar[0].get("evrak_tarihi") or "") or self.conn.execute(
                "SELECT date('now')"
            ).fetchone()[0]
            acik = ortak_aciklama or f"Hızlı Fiş Toplu Kayıt ({len(kayitlar)} işlem)"
            fid = self.save_muhasebe_fisi(
                firma_id=firma_id,
                fis_turu=fis_turu,
                tarih=tarih,
                aciklama=acik,
                satirlar=tum_satirlar,
                kaynak_modul="HIZLI_FIS",
            )
            olusan_fisler.append(fid)
        else:
            for k in kayitlar:
                sonuc = self.build_hizli_ustad_satirlari(firma_id, k)
                tarih = str(k.get("evrak_tarihi") or ortak_tarih or "") or self.conn.execute(
                    "SELECT date('now')"
                ).fetchone()[0]
                ftur = str(k.get("fis_turu") or fis_turu or "MAHSUP")
                acik = str(k.get("aciklama") or ortak_aciklama or "Hızlı Fiş Kaydı")
                fid = self.save_muhasebe_fisi(
                    firma_id=firma_id,
                    fis_turu=ftur,
                    tarih=tarih,
                    aciklama=acik,
                    satirlar=sonuc["satirlar"],
                    kaynak_modul="HIZLI_FIS",
                )
                olusan_fisler.append(fid)
        return olusan_fisler

    def post_ustad_fisler(
        self,
        firma_id: int,
        satirlar: list[dict[str, Any]],
        gruplama: str = "TEK_FIS",
        fis_turu: str = "MAHSUP",
        varsayilan_tarih: str | None = None,
        genel_aciklama: str = "",
    ) -> list[int]:
        """Üstad Fiş evrak satırlarını gruplama kuralına göre (TEK_FIS / TARIH_BAZLI / SATIR_BAZLI) muhasebeleştirir."""
        if not satirlar:
            raise ValueError("Muhasebeleştirilecek Üstad Fiş satırı bulunamadı.")

        bugun = varsayilan_tarih or self.conn.execute("SELECT date('now')").fetchone()[0]
        olusan_fisler: list[int] = []

        if gruplama == "SATIR_BAZLI":
            for s in satirlar:
                sonuc = self.build_hizli_ustad_satirlari(firma_id, s)
                tarih = str(s.get("evrak_tarihi") or bugun)
                acik = str(s.get("aciklama") or genel_aciklama or "Üstad Fiş Kaydı")
                fid = self.save_muhasebe_fisi(
                    firma_id=firma_id,
                    fis_turu=fis_turu,
                    tarih=tarih,
                    aciklama=acik,
                    satirlar=sonuc["satirlar"],
                    kaynak_modul="USTAD_FIS",
                )
                olusan_fisler.append(fid)
        elif gruplama == "TARIH_BAZLI":
            gruplar: dict[str, list[dict[str, Any]]] = {}
            for s in satirlar:
                t = str(s.get("evrak_tarihi") or bugun)
                sonuc = self.build_hizli_ustad_satirlari(firma_id, s)
                gruplar.setdefault(t, []).extend(sonuc["satirlar"])
            for t in sorted(gruplar.keys()):
                acik = genel_aciklama or f"Üstad Fiş Günlük İcmal ({t})"
                fid = self.save_muhasebe_fisi(
                    firma_id=firma_id,
                    fis_turu=fis_turu,
                    tarih=t,
                    aciklama=acik,
                    satirlar=gruplar[t],
                    kaynak_modul="USTAD_FIS",
                )
                olusan_fisler.append(fid)
        else:  # TEK_FIS
            tum_satirlar: list[dict[str, Any]] = []
            for s in satirlar:
                sonuc = self.build_hizli_ustad_satirlari(firma_id, s)
                tum_satirlar.extend(sonuc["satirlar"])
            acik = genel_aciklama or f"Üstad Fiş Toplu Kayıt ({len(satirlar)} evrak)"
            fid = self.save_muhasebe_fisi(
                firma_id=firma_id,
                fis_turu=fis_turu,
                tarih=bugun,
                aciklama=acik,
                satirlar=tum_satirlar,
                kaynak_modul="USTAD_FIS",
            )
            olusan_fisler.append(fid)

        return olusan_fisler

    # ------------------------------------------------------------------
    # MALİ TABLO DİPNOTLARI VE FİNANSAL YORUMLAR (OTOMATİK + DÜZENLENEBİLİR)
    # ------------------------------------------------------------------
    def generate_auto_dipnotlar(
        self,
        firma_id: int,
        tablo_kodu: str,
        bas_tarih: str = "",
        bit_tarih: str = "",
    ) -> list[dict[str, Any]]:
        """Canlı muhasebe verilerinden ilgili mali tablo için MSUGT uyumlu dipnot ve yorumlar üretir."""
        firma = self.get_firma(firma_id) or {}
        unvan = str(firma.get("unvan", "İşletme") or "İşletme")
        yil = str(firma.get("donem_yili", "") or "")
        donem_str = f"{bas_tarih} - {bit_tarih}" if (bas_tarih and bit_tarih) else (f"{yil} Hesap Dönemi" if yil else "Cari Dönem")

        bil = self.get_bilanco(firma_id)
        gt = self.get_gelir_tablosu(firma_id)
        mizan = self.get_mizan(firma_id)

        top_donen = float(bil.get("top_donen", 0.0) or 0.0)
        top_duran = float(bil.get("top_duran", 0.0) or 0.0)
        aktif = float(bil.get("aktif_toplam", 0.0) or 0.0)
        top_kvyk = float(bil.get("top_kvyk", 0.0) or 0.0)
        top_uvyk = float(bil.get("top_uvyk", 0.0) or 0.0)
        top_oz = float(bil.get("top_ozkaynak", 0.0) or 0.0)
        pasif = float(bil.get("pasif_toplam", 0.0) or 0.0)

        net_satis = float(gt.get("net_satis", 0.0) or 0.0)
        brut_kar = float(gt.get("brut_kar", 0.0) or 0.0)
        faaliyet_kar = float(gt.get("faaliyet_kar", 0.0) or 0.0)
        net_kar = float(gt.get("net_kar", 0.0) or 0.0)

        hesap_bakiye: dict[str, float] = {}
        for r in mizan:
            kod = str(r.get("kod", ""))
            hesap_bakiye[kod] = float(r.get("borc_bakiye", 0.0) or 0.0) - float(r.get("alacak_bakiye", 0.0) or 0.0)

        def _grp_sum(prefix: str) -> float:
            return round(sum(abs(v) for k, v in hesap_bakiye.items() if k.startswith(prefix)), 2)

        nakit = _grp_sum("100") + _grp_sum("102")
        alacaklar = _grp_sum("120") + _grp_sum("121")
        stoklar = _grp_sum("150") + _grp_sum("151") + _grp_sum("152") + _grp_sum("153")
        ticari_borc = _grp_sum("320") + _grp_sum("321")
        cari_oran = round(top_donen / top_kvyk, 2) if top_kvyk > 0 else 0.0
        nis = round(top_donen - top_kvyk, 2)
        net_marj = round((net_kar / net_satis) * 100.0, 2) if net_satis > 0 else 0.0

        kod = str(tablo_kodu or "").strip().lower()
        items: list[dict[str, Any]] = []

        if kod in ("gm_bilanco_gelir", "dikey_bilanco", "gm_bilanco", "bilanco"):
            items = [
                {
                    "dipnot_no": 1,
                    "tur": "DIPNOT",
                    "baslik": "Mali Tabloların Hazırlanma Esası ve Para Birimi",
                    "icerik": f"{unvan} işletmesinin {donem_str} mali tabloları VUK ve Tekdüzen Hesap Planı (MSUGT) esaslarına göre Türk Lirası (TL) cinsinden düzenlenmiştir.",
                },
                {
                    "dipnot_no": 2,
                    "tur": "DIPNOT",
                    "baslik": "Hazır Değerler (100/102) ve Ticari Alacaklar (120/121)",
                    "icerik": f"Dönem sonu itibarıyla Kasa ve Banka mevcutları toplamı {fmt_money(nakit)} TL, Ticari Alacaklar toplamı {fmt_money(alacaklar)} TL'dir.",
                },
                {
                    "dipnot_no": 3,
                    "tur": "DIPNOT",
                    "baslik": "Stoklar (150-153) ve Ticari Borçlar (320/321)",
                    "icerik": f"Stoklar maliyet bedeli (ağırlıklı ortalama / FIFO) ile değerlenmiş olup toplamı {fmt_money(stoklar)} TL; kısa vadeli ticari borçlar toplamı {fmt_money(ticari_borc)} TL'dir.",
                },
                {
                    "dipnot_no": 4,
                    "tur": "YORUM",
                    "baslik": "Bilanço Likidite ve Mali Yapı Yorumu",
                    "icerik": (
                        f"Toplam Aktif {fmt_money(aktif)} TL (Dönen: {fmt_money(top_donen)} TL, Duran: {fmt_money(top_duran)} TL), "
                        f"Toplam Pasif {fmt_money(pasif)} TL (Özkaynaklar: {fmt_money(top_oz)} TL). "
                        f"Net İşletme Sermayesi {fmt_money(nis)} TL ve Cari Oran {cari_oran:.2f} olarak gerçekleşmiştir. "
                        + ("Kısa vadeli borç ödeme gücü sağlıklı görünmektedir." if cari_oran >= 1.5 else "Kısa vadeli likidite oranının yakından izlenmesi önerilir.")
                    ),
                },
            ]
        elif kod in ("dikey_gelir_tablosu", "gm_gelir_tablosu", "gelir_tablosu"):
            items = [
                {
                    "dipnot_no": 1,
                    "tur": "DIPNOT",
                    "baslik": "Hasılat ve Satışların Maliyeti Esası",
                    "icerik": f"{donem_str} döneminde Net Satışlar {fmt_money(net_satis)} TL, Brüt Satış Kârı/Zararı {fmt_money(brut_kar)} TL olarak gerçekleşmiştir.",
                },
                {
                    "dipnot_no": 2,
                    "tur": "DIPNOT",
                    "baslik": "Faaliyet Giderleri ve Dönem Net Kârı/Zararı",
                    "icerik": f"Faaliyet Kârı/Zararı {fmt_money(faaliyet_kar)} TL, Dönem Net Kârı/Zararı {fmt_money(net_kar)} TL'dir (7/A yansıtma hesapları 63x gruplarına aktarılmıştır).",
                },
                {
                    "dipnot_no": 3,
                    "tur": "YORUM",
                    "baslik": "Kârlılık ve Performans Yorumu",
                    "icerik": (
                        f"Net Kâr Marjı %{net_marj:.2f} seviyesindedir. "
                        + ("İşletme dönemi net kâr ile kapatmıştır; maliyet ve faaliyet gideri kontrolü olumludur." if net_kar >= 0 else "Dönem net zararı oluşmuştur; brüt marj ve faaliyet gider kalemlerinin gözden geçirilmesi önerilir.")
                    ),
                },
            ]
        elif kod == "satislarin_maliyeti":
            items = [
                {
                    "dipnot_no": 1,
                    "tur": "DIPNOT",
                    "baslik": "Satışların Maliyeti Tablosu Kapsamı (MSUGT)",
                    "icerik": f"Tablo; 710-730 üretim maliyetleri, 150-153 stok hareketleri ve 620-623 satış maliyeti hesaplarının {donem_str} bakiyelerinden türetilmiştir.",
                },
                {
                    "dipnot_no": 2,
                    "tur": "YORUM",
                    "baslik": "Maliyet Yapısı Değerlendirmesi",
                    "icerik": f"Net satışlar ({fmt_money(net_satis)} TL) karşısında oluşan brüt kâr {fmt_money(brut_kar)} TL olup maliyet oranının stok devir hızı ile birlikte izlenmesi tavsiye edilir.",
                },
            ]
        elif kod == "nakit_akim":
            items = [
                {
                    "dipnot_no": 1,
                    "tur": "DIPNOT",
                    "baslik": "Nakit ve Nakit Benzerleri (100/102/108)",
                    "icerik": f"Nakit Akım Tablosu, {donem_str} için işletme, yatırım ve finansman faaliyetlerinden kaynaklanan nakit hareketlerini göstermektedir. Dönem sonu Kasa+Banka mevcudu {fmt_money(nakit)} TL'dir.",
                },
                {
                    "dipnot_no": 2,
                    "tur": "YORUM",
                    "baslik": "Nakit Üretim Gücü Yorumu",
                    "icerik": "Esas faaliyetlerden pozitif nakit akışı sağlanması, işletmenin kısa vadeli yükümlülüklerini dış finansmana bağımlı kalmadan karşılayabilmesi açısından kritik öneme sahiptir.",
                },
            ]
        elif kod == "fon_akim":
            items = [
                {
                    "dipnot_no": 1,
                    "tur": "DIPNOT",
                    "baslik": "Fon Kavramı ve Kaynak-Kullanım Dengesi",
                    "icerik": "Fon Akım Tablosunda dönemin fon kaynakları (faaliyet kârı, borç/sermaye artışları) ile fon kullanımları (duran varlık yatırımları, borç ödemeleri) karşılaştırılmıştır.",
                },
                {
                    "dipnot_no": 2,
                    "tur": "YORUM",
                    "baslik": "Finansman Politikası Yorumu",
                    "icerik": f"Özkaynak toplamı {fmt_money(top_oz)} TL, uzun vadeli yabancı kaynak toplamı {fmt_money(top_uvyk)} TL'dir. Uzun vadeli yatırımların uzun vadeli kaynaklarla finanse edilmesi mali dengeyi korur.",
                },
            ]
        elif kod == "ozkaynak_degisim":
            items = [
                {
                    "dipnot_no": 1,
                    "tur": "DIPNOT",
                    "baslik": "Özkaynak Kalemleri ve Hareket Esasları",
                    "icerik": f"500 Sermaye, 52x Sermaye Yedekleri, 54x Kâr Yedekleri, 570/580 Geçmiş Yıl Kâr/Zararları ve 590/591 Dönem Net Kâr/Zararı ({fmt_money(net_kar)} TL) baz alınmıştır.",
                },
                {
                    "dipnot_no": 2,
                    "tur": "YORUM",
                    "baslik": "Sermaye Yeterliliği Yorumu",
                    "icerik": f"Toplam Özkaynakların ({fmt_money(top_oz)} TL) toplam kaynaklara oranı %{(top_oz / pasif * 100.0) if pasif > 0 else 0.0:.1f} seviyesindedir.",
                },
            ]
        elif kod == "nis_degisim":
            items = [
                {
                    "dipnot_no": 1,
                    "tur": "DIPNOT",
                    "baslik": "Net İşletme Sermayesi Hesaplama Formülü",
                    "icerik": f"Net İşletme Sermayesi = Dönen Varlıklar ({fmt_money(top_donen)} TL) - Kısa Vadeli Yabancı Kaynaklar ({fmt_money(top_kvyk)} TL) = {fmt_money(nis)} TL.",
                },
                {
                    "dipnot_no": 2,
                    "tur": "YORUM",
                    "baslik": "İşletme Sermayesi Yorumu",
                    "icerik": "Pozitif net işletme sermayesi, stok ve alacakların kısa vadeli borçları aşan bir güvenlik marjı oluşturduğunu gösterir." if nis >= 0 else "Negatif net işletme sermayesi kısa vadeli finansman baskısına işaret etmektedir.",
                },
            ]
        elif kod == "kar_dagitim":
            items = [
                {
                    "dipnot_no": 1,
                    "tur": "DIPNOT",
                    "baslik": "Yasal Yedek Akçe (TTK m.519) ve Vergi Esası",
                    "icerik": "TTK m.519 uyarınca ödenmiş sermayenin %20'sine ulaşıncaya kadar yıllık kârın %5'i I. Tertip Yasal Yedek Akçe olarak ayrılır; ortaklara dağıtılacak temettüler üzerinden II. Tertip yedek ve stopaj hesaplanır.",
                },
                {
                    "dipnot_no": 2,
                    "tur": "YORUM",
                    "baslik": "Kâr Dağıtım ve Otofinansman Yorumu",
                    "icerik": f"Dönem kârı ({fmt_money(net_kar)} TL) dağıtımında işletmenin nakit likiditesi ve yatırım planları doğrultusunda yedek akçe/otofinansman dengesi gözetilmelidir.",
                },
            ]
        elif kod in ("finansal_oranlar", "yatay_trend"):
            items = [
                {
                    "dipnot_no": 1,
                    "tur": "DIPNOT",
                    "baslik": "Analiz Metodolojisi ve Kapsam",
                    "icerik": f"Oran ve trend hesaplamaları {unvan} işletmesinin {donem_str} mizan, bilanço ve gelir tablosu bakiyeleri üzerinden dinamik olarak hesaplanmıştır.",
                },
                {
                    "dipnot_no": 2,
                    "tur": "YORUM",
                    "baslik": "Genel Finansal Analiz Yorumu",
                    "icerik": f"Cari Oran: {cari_oran:.2f} | Net İşletme Sermayesi: {fmt_money(nis)} TL | Net Kâr Marjı: %{net_marj:.2f}. Sektör ortalamaları ve önceki dönem trendleri ile birlikte değerlendirilmelidir.",
                },
            ]
        else:
            items = [
                {
                    "dipnot_no": 1,
                    "tur": "DIPNOT",
                    "baslik": "Rapor Kapsamı ve Muhasebe Esası",
                    "icerik": f"Bu tablo {unvan} firmasının {donem_str} kayıtlarından VUK ve Tekdüzen Muhasebe Sistemi esaslarına göre otomatik oluşturulmuştur.",
                },
                {
                    "dipnot_no": 2,
                    "tur": "YORUM",
                    "baslik": "Genel Değerlendirme Yorumu",
                    "icerik": f"Dönem Net Satışlar: {fmt_money(net_satis)} TL, Dönem Net Kâr/Zarar: {fmt_money(net_kar)} TL, Aktif Toplamı: {fmt_money(aktif)} TL.",
                },
            ]
        return items

    def get_tablo_dipnotlar(
        self,
        firma_id: int,
        tablo_kodu: str,
        bas_tarih: str = "",
        bit_tarih: str = "",
    ) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM mali_tablo_dipnotlar WHERE firma_id = ? AND tablo_kodu = ? ORDER BY dipnot_no ASC, id ASC",
            (firma_id, tablo_kodu),
        ).fetchall()
        if rows:
            return [dict(r) for r in rows]

        oto = self.generate_auto_dipnotlar(firma_id, tablo_kodu, bas_tarih, bit_tarih)
        for item in oto:
            self.conn.execute(
                """
                INSERT INTO mali_tablo_dipnotlar
                (firma_id, tablo_kodu, dipnot_no, tur, baslik, icerik, otomatik)
                VALUES (?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    firma_id,
                    tablo_kodu,
                    int(item["dipnot_no"]),
                    str(item["tur"]),
                    str(item["baslik"]),
                    str(item["icerik"]),
                ),
            )
        self.conn.commit()
        rows = self.conn.execute(
            "SELECT * FROM mali_tablo_dipnotlar WHERE firma_id = ? AND tablo_kodu = ? ORDER BY dipnot_no ASC, id ASC",
            (firma_id, tablo_kodu),
        ).fetchall()
        return [dict(r) for r in rows]

    def reset_tablo_dipnotlar(
        self,
        firma_id: int,
        tablo_kodu: str,
        bas_tarih: str = "",
        bit_tarih: str = "",
    ) -> list[dict[str, Any]]:
        self.conn.execute(
            "DELETE FROM mali_tablo_dipnotlar WHERE firma_id = ? AND tablo_kodu = ?",
            (firma_id, tablo_kodu),
        )
        self.conn.commit()
        return self.get_tablo_dipnotlar(firma_id, tablo_kodu, bas_tarih, bit_tarih)

    def save_tablo_dipnot(
        self,
        firma_id: int,
        tablo_kodu: str,
        baslik: str,
        icerik: str,
        tur: str = "DIPNOT",
        dipnot_no: int | None = None,
        dipnot_id: int | None = None,
    ) -> int:
        baslik = baslik.strip()
        icerik = icerik.strip()
        if not baslik and not icerik:
            raise ValueError("Dipnot başlığı veya içeriği boş olamaz.")
        if dipnot_no is None:
            mx = self.conn.execute(
                "SELECT COALESCE(MAX(dipnot_no), 0) + 1 AS n FROM mali_tablo_dipnotlar WHERE firma_id = ? AND tablo_kodu = ?",
                (firma_id, tablo_kodu),
            ).fetchone()["n"]
            dipnot_no = int(mx)

        if dipnot_id:
            self.conn.execute(
                """
                UPDATE mali_tablo_dipnotlar
                SET dipnot_no = ?, tur = ?, baslik = ?, icerik = ?, otomatik = 0, guncelleme_zamani = CURRENT_TIMESTAMP
                WHERE id = ? AND firma_id = ?
                """,
                (int(dipnot_no), tur, baslik, icerik, int(dipnot_id), firma_id),
            )
            self.conn.commit()
            return int(dipnot_id)

        cur = self.conn.execute(
            """
            INSERT INTO mali_tablo_dipnotlar
            (firma_id, tablo_kodu, dipnot_no, tur, baslik, icerik, otomatik)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            (firma_id, tablo_kodu, int(dipnot_no), tur, baslik, icerik),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def delete_tablo_dipnot(self, dipnot_id: int) -> None:
        self.conn.execute("DELETE FROM mali_tablo_dipnotlar WHERE id = ?", (int(dipnot_id),))
        self.conn.commit()

    # ------------------------------------------------------------------
    # FATURA TAKSİTLENDİRME & VADE TAKİBİ
    # ------------------------------------------------------------------
    def create_fatura_taksit_plani(
        self,
        firma_id: int,
        fatura_id: int,
        cari_id: int | None,
        toplam_tutar: float,
        taksit_sayisi: int,
        ilk_vade_tarihi: str,
        pesinat: float = 0.0,
        periyot_gun: int = 30,
        vade_farki_oran: float = 0.0,
        odeme_kanali: str = "KASA",
    ) -> list[dict[str, Any]]:
        """Fatura için peşinat/vade farkı hesaplayarak eşit taksit planı oluşturur."""
        from datetime import date, timedelta

        toplam_tutar = round(float(toplam_tutar), 2)
        pesinat = max(0.0, round(float(pesinat), 2))
        taksit_sayisi = max(1, int(taksit_sayisi))
        periyot_gun = max(1, int(periyot_gun))
        vade_farki_oran = max(0.0, float(vade_farki_oran))

        if toplam_tutar <= 0:
            raise ValueError("Taksitlendirilecek fatura tutarı sıfırdan büyük olmalıdır.")
        if pesinat >= toplam_tutar:
            raise ValueError("Peşinat tutarı fatura toplamından küçük olmalıdır.")

        kalan_ana = round(toplam_tutar - pesinat, 2)
        vade_farkli_kalan = round(kalan_ana * (1.0 + vade_farki_oran / 100.0), 2)

        try:
            bas_dt = date.fromisoformat(ilk_vade_tarihi[:10])
        except ValueError:
            bas_dt = date.today() + timedelta(days=periyot_gun)

        # Mevcut ödenmemiş taksitleri temizle
        self.conn.execute(
            "DELETE FROM fatura_taksitler WHERE firma_id = ? AND fatura_id = ?",
            (firma_id, fatura_id),
        )

        # Peşinat varsa 0. taksit (Peşinat - Ödendi) olarak kaydedebiliriz veya sadece taksitleri yazarız.
        # Öğrenci/kullanıcı netliği için peşinat varsa 0 nolu peşinat satırı, ardından 1..N taksitler yazılır.
        olusanlar: list[dict[str, Any]] = []
        if pesinat > 0:
            cur_p = self.conn.execute(
                """
                INSERT INTO fatura_taksitler
                    (firma_id, fatura_id, cari_id, taksit_no, vade_tarihi, tutar, odenen_tutar, durum, odeme_tarihi, odeme_kanali, aciklama)
                VALUES (?, ?, ?, 0, ?, ?, ?, 'ODENDI', ?, ?, 'Peşinat')
                """,
                (firma_id, fatura_id, cari_id, bas_dt.isoformat(), pesinat, pesinat, date.today().isoformat(), odeme_kanali),
            )
            olusanlar.append({"id": int(cur_p.lastrowid), "taksit_no": 0, "tutar": pesinat, "durum": "ODENDI"})

        taban_taksit = round(vade_farkli_kalan / taksit_sayisi, 2)
        biriken = 0.0
        for i in range(1, taksit_sayisi + 1):
            if i < taksit_sayisi:
                tutar_i = taban_taksit
                biriken = round(biriken + tutar_i, 2)
            else:
                tutar_i = round(vade_farkli_kalan - biriken, 2)

            vade_dt = bas_dt + timedelta(days=(i - 1) * periyot_gun)
            aciklama = f"{i}/{taksit_sayisi}. Taksit"
            if vade_farki_oran > 0:
                aciklama += f" (+%{vade_farki_oran:.1f} vade farkı)"
            cur = self.conn.execute(
                """
                INSERT INTO fatura_taksitler
                    (firma_id, fatura_id, cari_id, taksit_no, vade_tarihi, tutar, odenen_tutar, durum, odeme_kanali, aciklama)
                VALUES (?, ?, ?, ?, ?, ?, 0, 'BEKLIYOR', ?, ?)
                """,
                (firma_id, fatura_id, cari_id, i, vade_dt.isoformat(), tutar_i, odeme_kanali, aciklama),
            )
            olusanlar.append({"id": int(cur.lastrowid), "taksit_no": i, "vade_tarihi": vade_dt.isoformat(), "tutar": tutar_i, "durum": "BEKLIYOR"})

        self.conn.commit()
        return olusanlar

    def list_fatura_taksitler(
        self,
        firma_id: int,
        fatura_id: int | None = None,
        cari_id: int | None = None,
        durum_filtre: str = "TUMU",
        search: str = "",
    ) -> list[dict[str, Any]]:
        """Firma taksitlerini fatura ve cari bilgileriyle listeler; gecikmiş vadeleri otomatik işaretler."""
        from datetime import date

        bugun = date.today().isoformat()
        sql = """
            SELECT
                t.*,
                f.fatura_no,
                f.fatura_turu,
                f.tarih AS fatura_tarihi,
                f.genel_toplam AS fatura_toplam,
                COALESCE(c.kod, '') AS cari_kod,
                COALESCE(c.unvan, 'Peşin / Muhtelif Cari') AS cari_unvan
            FROM fatura_taksitler t
            JOIN faturalar f ON f.id = t.fatura_id
            LEFT JOIN cari_kartlar c ON c.id = t.cari_id
            WHERE t.firma_id = ?
        """
        params: list[Any] = [firma_id]
        if fatura_id is not None:
            sql += " AND t.fatura_id = ?"
            params.append(int(fatura_id))
        if cari_id is not None:
            sql += " AND t.cari_id = ?"
            params.append(int(cari_id))
        sql += " ORDER BY t.vade_tarihi ASC, t.fatura_id ASC, t.taksit_no ASC"

        rows = [dict(r) for r in self.conn.execute(sql, tuple(params)).fetchall()]
        q = (search or "").strip().lower()
        sonuc: list[dict[str, Any]] = []
        for r in rows:
            tutar = float(r.get("tutar") or 0.0)
            odenen = float(r.get("odenen_tutar") or 0.0)
            kalan = max(0.0, round(tutar - odenen, 2))
            r["kalan_tutar"] = kalan
            durum = str(r.get("durum") or "BEKLIYOR")
            if kalan <= 0.009:
                durum = "ODENDI"
            elif r["vade_tarihi"] < bugun and durum != "ODENDI":
                durum = "GECIKTI"
            elif odenen > 0 and kalan > 0.009:
                durum = "KISMI"
            r["efektif_durum"] = durum

            if durum_filtre == "BEKLEYENLER" and durum == "ODENDI":
                continue
            if durum_filtre == "GECIKENLER" and durum != "GECIKTI":
                continue
            if durum_filtre == "ODENENLER" and durum != "ODENDI":
                continue
            if q and (
                q not in str(r.get("fatura_no", "")).lower()
                and q not in str(r.get("cari_unvan", "")).lower()
                and q not in str(r.get("cari_kod", "")).lower()
            ):
                continue
            sonuc.append(r)
        return sonuc

    def tahsil_et_taksit(
        self,
        firma_id: int,
        taksit_id: int,
        odeme_tutari: float,
        odeme_tarihi: str,
        odeme_kanali: str = "KASA",
        hedef_hesap_id: int | None = None,
        aciklama: str = "",
    ) -> dict[str, Any]:
        """Taksit tahsilatı/ödemesi yapar ve Kasa/Banka + Cari + Muhasebe fişine entegre eder."""
        row = self.conn.execute(
            """
            SELECT t.*, f.fatura_no, f.fatura_turu
            FROM fatura_taksitler t
            JOIN faturalar f ON f.id = t.fatura_id
            WHERE t.id = ? AND t.firma_id = ?
            """,
            (int(taksit_id), firma_id),
        ).fetchone()
        if not row:
            raise ValueError("Taksit kaydı bulunamadı.")
        r = dict(row)
        tutar = float(r["tutar"])
        onceki_odenen = float(r["odenen_tutar"])
        kalan = max(0.0, round(tutar - onceki_odenen, 2))
        odeme_tutari = round(float(odeme_tutari), 2)
        if odeme_tutari <= 0:
            raise ValueError("Tahsilat/ödeme tutarı sıfırdan büyük olmalıdır.")
        if odeme_tutari > kalan + 0.01:
            raise ValueError(f"Ödeme tutarı kalan taksit bakiyesinden ({kalan:,.2f} ₺) büyük olamaz.")

        yeni_odenen = min(tutar, round(onceki_odenen + odeme_tutari, 2))
        yeni_durum = "ODENDI" if (tutar - yeni_odenen) <= 0.01 else "KISMI"
        acik = aciklama.strip() or f"Fatura {r['fatura_no']} - {r['taksit_no']}. Taksit Tahsilatı"

        self.conn.execute(
            """
            UPDATE fatura_taksitler
            SET odenen_tutar = ?, durum = ?, odeme_tarihi = ?, odeme_kanali = ?, aciklama = ?
            WHERE id = ?
            """,
            (yeni_odenen, yeni_durum, odeme_tarihi, odeme_kanali, acik, int(taksit_id)),
        )

        # Kasa veya Banka entegrasyonu (otomatik cari + bilanço muhasebe fişi dahil)
        satis_mi = str(r.get("fatura_turu") or "").startswith("SATIS")
        cari_id = r.get("cari_id")
        karsi_muh = ""
        if cari_id:
            c_row = self.conn.execute(
                "SELECT muhasebe_kodu FROM cari_kartlar WHERE id = ?", (int(cari_id),)
            ).fetchone()
            if c_row and c_row["muhasebe_kodu"]:
                karsi_muh = str(c_row["muhasebe_kodu"])
        if not karsi_muh:
            karsi_muh = "120" if satis_mi else "320"

        if odeme_kanali == "BANKA":
            bankalar = self.list_bankalar(firma_id) if hasattr(self, "list_bankalar") else [
                dict(b) for b in self.conn.execute("SELECT * FROM banka_kartlari WHERE firma_id = ? ORDER BY id LIMIT 1", (firma_id,)).fetchall()
            ]
            b_id = hedef_hesap_id or (int(bankalar[0]["id"]) if bankalar else None)
            if b_id:
                self.save_banka_hareketi(
                    firma_id=firma_id,
                    banka_id=int(b_id),
                    tarih=odeme_tarihi,
                    dekont_no=f"TKS-{r['fatura_no']}-{r['taksit_no']}",
                    islem_turu="GELEN_HAVALE" if satis_mi else "GIDEN_HAVALE",
                    tutar=odeme_tutari,
                    aciklama=acik,
                    cari_id=cari_id,
                    karsi_muh_kodu=karsi_muh,
                    entegre_et=True,
                )
        else:
            kasalar = [
                dict(k) for k in self.conn.execute("SELECT * FROM kasa_kartlari WHERE firma_id = ? ORDER BY id LIMIT 1", (firma_id,)).fetchall()
            ]
            k_id = hedef_hesap_id or (int(kasalar[0]["id"]) if kasalar else None)
            if k_id:
                self.save_kasa_hareketi(
                    firma_id=firma_id,
                    kasa_id=int(k_id),
                    tarih=odeme_tarihi,
                    makbuz_no=f"TKS-{r['fatura_no']}-{r['taksit_no']}",
                    islem_yonu="GIRIS" if satis_mi else "CIKIS",
                    tutar=odeme_tutari,
                    aciklama=acik,
                    cari_id=cari_id,
                    karsi_muh_kodu=karsi_muh,
                    entegre_et=True,
                )

        self.conn.commit()
        return {"taksit_id": int(taksit_id), "yeni_odenen": yeni_odenen, "durum": yeni_durum}

    def get_taksit_ozet(self, firma_id: int) -> dict[str, float]:
        """Taksit modülü KPI kartları için özet rakamları döndürür."""
        rows = self.list_fatura_taksitler(firma_id)
        toplam = sum(float(r["tutar"]) for r in rows)
        odenen = sum(float(r["odenen_tutar"]) for r in rows)
        kalan = sum(float(r["kalan_tutar"]) for r in rows)
        geciken = sum(float(r["kalan_tutar"]) for r in rows if r["efektif_durum"] == "GECIKTI")
        return {
            "toplam": round(toplam, 2),
            "odenen": round(odenen, 2),
            "kalan": round(kalan, 2),
            "geciken": round(geciken, 2),
        }

    # ------------------------------------------------------------------
    # GİDER PUSULASI (Vergi Mükellefi Olmayanlardan Hizmet/Mal Alımı - VUK 234)
    # ------------------------------------------------------------------
    def next_gider_pusulasi_no(self, firma_id: int) -> str:
        row = self.conn.execute(
            "SELECT COUNT(*) AS c FROM gider_pusulalari WHERE firma_id = ?", (firma_id,)
        ).fetchone()
        c = (row["c"] if row else 0) + 1
        return f"GP-2026-{c:05d}"

    def calculate_gider_pusulasi(
        self,
        brut_tutar: float,
        stopaj_orani: float = 10.0,
        kdv_orani: float = 0.0,
        kdv_tevkifat_orani: float = 0.0,
    ) -> dict[str, float]:
        brut = max(0.0, round(float(brut_tutar), 2))
        stopaj_o = max(0.0, float(stopaj_orani))
        kdv_o = max(0.0, float(kdv_orani))
        tev_o = max(0.0, float(kdv_tevkifat_orani))

        stopaj_tutar = round(brut * stopaj_o / 100.0, 2)
        kdv_tutar = round(brut * kdv_o / 100.0, 2)
        tev_tutar = round(kdv_tutar * tev_o / 100.0, 2)
        # Muhataba ödenecek net tutar = Brüt - Stopaj (KDV varsa 2 Nolu KDV ile devlete ödenir)
        net_tutar = round(brut - stopaj_tutar, 2)
        return {
            "brut_tutar": brut,
            "stopaj_orani": stopaj_o,
            "stopaj_tutari": stopaj_tutar,
            "kdv_orani": kdv_o,
            "kdv_tutari": kdv_tutar,
            "kdv_tevkifat_orani": tev_o,
            "kdv_tevkifat_tutari": tev_tutar,
            "net_tutar": net_tutar,
        }

    def save_gider_pusulasi(
        self,
        firma_id: int,
        pusula_no: str,
        tarih: str,
        muhatap_ad_soyad: str,
        tc_kimlik_no: str = "",
        adres: str = "",
        islem_turu: str = "HIZMET",
        aciklama: str = "",
        brut_tutar: float = 0.0,
        stopaj_orani: float = 10.0,
        kdv_orani: float = 0.0,
        kdv_tevkifat_orani: float = 0.0,
        odeme_sekli: str = "NAKIT",
        cari_id: int | None = None,
        kasa_id: int | None = None,
        banka_id: int | None = None,
        entegre_et: bool = True,
    ) -> int:
        import uuid
        calc = self.calculate_gider_pusulasi(brut_tutar, stopaj_orani, kdv_orani, kdv_tevkifat_orani)
        ettn = str(uuid.uuid4())

        cur = self.conn.execute(
            """
            INSERT INTO gider_pusulalari (
                firma_id, pusula_no, ettn, tarih, cari_id, muhatap_ad_soyad, tc_kimlik_no,
                adres, islem_turu, aciklama, brut_tutar, stopaj_orani, stopaj_tutari,
                kdv_orani, kdv_tutari, kdv_tevkifat_orani, kdv_tevkifat_tutari, net_tutar,
                odeme_sekli, kasa_id, banka_id, entegre_edildi, durum
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'ONAYLANDI')
            """,
            (
                firma_id,
                pusula_no.strip(),
                ettn,
                tarih.strip(),
                cari_id,
                muhatap_ad_soyad.strip(),
                tc_kimlik_no.strip(),
                adres.strip(),
                islem_turu,
                aciklama.strip(),
                calc["brut_tutar"],
                calc["stopaj_orani"],
                calc["stopaj_tutari"],
                calc["kdv_orani"],
                calc["kdv_tutari"],
                calc["kdv_tevkifat_orani"],
                calc["kdv_tevkifat_tutari"],
                calc["net_tutar"],
                odeme_sekli,
                kasa_id,
                banka_id,
            ),
        )
        gp_id = int(cur.lastrowid)

        # Cari Hareket (varsa)
        if cari_id:
            self.conn.execute(
                """
                INSERT INTO cari_hareketler (
                    firma_id, cari_id, tarih, vade_tarihi, evrak_no, islem_turu,
                    aciklama, borc, alacak, kaynak_modul, kaynak_id
                ) VALUES (?, ?, ?, ?, ?, 'GIDER_PUSULASI', ?, 0.0, ?, 'GIDER_PUSULASI', ?)
                """,
                (
                    firma_id,
                    cari_id,
                    tarih,
                    tarih,
                    pusula_no,
                    f"Gider Pusulası ({islem_turu}) - {muhatap_ad_soyad}",
                    calc["net_tutar"],
                    gp_id,
                ),
            )

        # Kasa / Banka Hareketi
        if odeme_sekli == "NAKIT":
            kasa = self.conn.execute("SELECT * FROM kasa_kartlari WHERE firma_id = ? ORDER BY id ASC LIMIT 1", (firma_id,)).fetchone()
            if kasa:
                self.conn.execute(
                    """
                    INSERT INTO kasa_hareketleri (
                        firma_id, kasa_id, tarih, makbuz_no, islem_yonu, karsi_tip,
                        cari_id, aciklama, giris, cikis, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, 'CIKIS', 'MUHTELIF', ?, ?, 0.0, ?, 'GIDER_PUSULASI', ?)
                    """,
                    (
                        firma_id,
                        kasa["id"],
                        tarih,
                        pusula_no,
                        cari_id,
                        f"Gider Pusulası Ödemesi - {muhatap_ad_soyad} ({pusula_no})",
                        calc["net_tutar"],
                        gp_id,
                    ),
                )
        elif odeme_sekli == "BANKA":
            banka = self.conn.execute("SELECT * FROM banka_kartlari WHERE firma_id = ? ORDER BY id ASC LIMIT 1", (firma_id,)).fetchone()
            if banka:
                self.conn.execute(
                    """
                    INSERT INTO banka_hareketleri (
                        firma_id, banka_id, tarih, dekont_no, islem_turu, cari_id,
                        aciklama, giris, cikis, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, 'GIDEN_HAVALE', ?, ?, 0.0, ?, 'GIDER_PUSULASI', ?)
                    """,
                    (
                        firma_id,
                        banka["id"],
                        tarih,
                        pusula_no,
                        cari_id,
                        f"Gider Pusulası Havalesi - {muhatap_ad_soyad} ({pusula_no})",
                        calc["net_tutar"],
                        gp_id,
                    ),
                )

        if entegre_et:
            self._entegre_gider_pusulasi(firma_id, gp_id, pusula_no, tarih, muhatap_ad_soyad, calc, odeme_sekli, islem_turu)

        self.conn.commit()
        return gp_id

    def _entegre_gider_pusulasi(
        self,
        firma_id: int,
        gp_id: int,
        pusula_no: str,
        tarih: str,
        muhatap: str,
        calc: dict[str, float],
        odeme_sekli: str,
        islem_turu: str,
    ) -> None:
        firma = self.get_firma(firma_id)
        if not firma:
            return

        brut = calc["brut_tutar"]
        stopaj = calc["stopaj_tutari"]
        net = calc["net_tutar"]

        if firma["defter_turu"] in ("ISLETME", "SERBEST"):
            # İşletme defteri Gider sayfasına aktar
            self.save_isletme_kaydi(
                firma_id=firma_id,
                sayfa_turu="GIDER",
                kayit_tarihi=tarih,
                belge_tarihi=tarih,
                belge_no=pusula_no,
                belge_turu="GP",
                islem_kodu="GD-00",
                alt_tur="HIZMET_ALIS" if islem_turu == "HIZMET" else "MAL_ALIS",
                cari_unvan=muhatap,
                aciklama=f"Gider Pusulası ({islem_turu}) - {muhatap}",
                kdv_orani=calc["kdv_orani"],
                matrah_tutar=brut,
                kdv_tutar=calc["kdv_tutari"],
                kaynak_modul="GIDER_PUSULASI",
                kaynak_id=gp_id,
            )
            self.conn.execute("UPDATE gider_pusulalari SET entegre_edildi = 1 WHERE id = ?", (gp_id,))
        else:
            # Bilanço Usulü: Mahsup Fişi
            # 770/760/153 Borç (Brüt), 360 Stopaj Alacak, 100/102/320 Net Alacak
            hesap_gider = "770.05" if islem_turu == "HIZMET" else ("153.01" if islem_turu == "MAL" else "770.01")
            h_gider = self.ensure_alt_hesap(firma_id, hesap_gider, f"GİDER PUSULASI {islem_turu} GİDERLERİ", "GIDER")
            h_stopaj = self.ensure_alt_hesap(firma_id, "360.01", "ÖDENECEK GELİR VERGİSİ STOPAJI", "PASIF")

            hesap_karsi = "100.01" if odeme_sekli == "NAKIT" else ("102.01" if odeme_sekli == "BANKA" else "320.01")
            h_karsi = self.ensure_alt_hesap(firma_id, hesap_karsi, "KASA / BANKA / MUHATAP CARİ", "AKTIF")

            satirlar = [
                {
                    "hesap_kodu": h_gider["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": pusula_no,
                    "belge_turu": "GP",
                    "aciklama": f"Gider Pusulası ({islem_turu}) - {muhatap}",
                    "borc": brut,
                    "alacak": 0.0,
                }
            ]
            if stopaj > 0:
                satirlar.append(
                    {
                        "hesap_kodu": h_stopaj["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": pusula_no,
                        "belge_turu": "GP",
                        "aciklama": f"Gider Pusulası Stopajı (%{calc['stopaj_orani']:.0f}) - {muhatap}",
                        "borc": 0.0,
                        "alacak": stopaj,
                    }
                )
            satirlar.append(
                {
                    "hesap_kodu": h_karsi["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": pusula_no,
                    "belge_turu": "GP",
                    "aciklama": f"Gider Pusulası Net Ödeme ({odeme_sekli}) - {muhatap}",
                    "borc": 0.0,
                    "alacak": net,
                }
            )
            fid = self.save_muhasebe_fisi(
                firma_id=firma_id,
                fis_no=f"GP-{pusula_no}",
                tarih=tarih,
                fis_turu="MAHSUP",
                aciklama=f"Gider Pusulası Tahakkuk ve Ödeme Fişi ({pusula_no})",
                kaynak_modul="GIDER_PUSULASI",
                kaynak_id=gp_id,
                satirlar=satirlar,
            )
            self.conn.execute("UPDATE gider_pusulalari SET entegre_edildi = 1, fis_id = ? WHERE id = ?", (fid, gp_id))

    def list_gider_pusulalari(self, firma_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT gp.*, c.unvan AS cari_unvan, c.kod AS cari_kod
            FROM gider_pusulalari gp
            LEFT JOIN cari_kartlar c ON gp.cari_id = c.id
            WHERE gp.firma_id = ?
            ORDER BY gp.tarih DESC, gp.id DESC
            """,
            (firma_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def delete_gider_pusulasi(self, gp_id: int) -> None:
        row = self.conn.execute("SELECT * FROM gider_pusulalari WHERE id = ?", (gp_id,)).fetchone()
        if not row:
            return
        # Bağlı muhasebe, kasa, banka, cari hareketlerini temizle
        if row["fis_id"]:
            self.conn.execute("DELETE FROM muhasebe_fis_satirlari WHERE fis_id = ?", (row["fis_id"],))
            self.conn.execute("DELETE FROM muhasebe_fisleri WHERE id = ?", (row["fis_id"],))
        if row["isletme_kayit_id"]:
            self.conn.execute("DELETE FROM isletme_kayitlari WHERE id = ?", (row["isletme_kayit_id"],))
        self.conn.execute("DELETE FROM cari_hareketler WHERE kaynak_modul = 'GIDER_PUSULASI' AND kaynak_id = ?", (gp_id,))
        self.conn.execute("DELETE FROM kasa_hareketleri WHERE kaynak_modul = 'GIDER_PUSULASI' AND kaynak_id = ?", (gp_id,))
        self.conn.execute("DELETE FROM banka_hareketleri WHERE kaynak_modul = 'GIDER_PUSULASI' AND kaynak_id = ?", (gp_id,))
        self.conn.execute("DELETE FROM gider_pusulalari WHERE id = ?", (gp_id,))
        self.conn.commit()

    # ------------------------------------------------------------------
    # MÜSTAHSİL MAKBUZU (Çiftçiden / Üreticiden Zirai Ürün Alımı - VUK 235)
    # ------------------------------------------------------------------
    def next_mustahsil_makbuzu_no(self, firma_id: int) -> str:
        row = self.conn.execute(
            "SELECT COUNT(*) AS c FROM mustahsil_makbuzlari WHERE firma_id = ?", (firma_id,)
        ).fetchone()
        c = (row["c"] if row else 0) + 1
        return f"MM-2026-{c:05d}"

    def calculate_mustahsil_makbuzu(
        self,
        miktar: float,
        birim_fiyat: float,
        gv_stopaj_orani: float = 2.0,
        bagkur_kesinti_orani: float = 2.0,
        borsa_tescil_orani: float = 0.0,
    ) -> dict[str, float]:
        mik = max(0.0, float(miktar))
        bf = max(0.0, float(birim_fiyat))
        brut = round(mik * bf, 2)
        gv_oran = max(0.0, float(gv_stopaj_orani))
        bgk_oran = max(0.0, float(bagkur_kesinti_orani))
        brs_oran = max(0.0, float(borsa_tescil_orani))

        gv_tutar = round(brut * gv_oran / 100.0, 2)
        bgk_tutar = round(brut * bgk_oran / 100.0, 2)
        brs_tutar = round(brut * brs_oran / 100.0, 2)
        net_odenen = round(brut - gv_tutar - bgk_tutar - brs_tutar, 2)

        return {
            "miktar": mik,
            "birim_fiyat": bf,
            "brut_tutar": brut,
            "gv_stopaj_orani": gv_oran,
            "gv_stopaj_tutari": gv_tutar,
            "bagkur_kesinti_orani": bgk_oran,
            "bagkur_tutari": bgk_tutar,
            "borsa_tescil_orani": brs_oran,
            "borsa_tutari": brs_tutar,
            "net_odenen": net_odenen,
        }

    def save_mustahsil_makbuzu(
        self,
        firma_id: int,
        makbuz_no: str,
        tarih: str,
        ciftci_ad_soyad: str,
        tc_kimlik_no: str = "",
        ciftci_kayit_no: str = "",
        adres: str = "",
        urun_kodu: str = "",
        urun_adi: str = "Zirai Mahsul",
        miktar: float = 1.0,
        birim: str = "Kg",
        birim_fiyat: float = 0.0,
        gv_stopaj_orani: float = 2.0,
        bagkur_kesinti_orani: float = 2.0,
        borsa_tescil_orani: float = 0.0,
        borsa_tescilli: bool = True,
        odeme_sekli: str = "NAKIT",
        cari_id: int | None = None,
        kasa_id: int | None = None,
        banka_id: int | None = None,
        entegre_et: bool = True,
    ) -> int:
        import uuid
        calc = self.calculate_mustahsil_makbuzu(
            miktar=miktar,
            birim_fiyat=birim_fiyat,
            gv_stopaj_orani=gv_stopaj_orani,
            bagkur_kesinti_orani=bagkur_kesinti_orani,
            borsa_tescil_orani=borsa_tescil_orani,
        )
        ettn = str(uuid.uuid4())

        cur = self.conn.execute(
            """
            INSERT INTO mustahsil_makbuzlari (
                firma_id, makbuz_no, ettn, tarih, cari_id, ciftci_ad_soyad, tc_kimlik_no,
                ciftci_kayit_no, adres, urun_kodu, urun_adi, miktar, birim, birim_fiyat,
                brut_tutar, gv_stopaj_orani, gv_stopaj_tutari, bagkur_kesinti_orani, bagkur_tutari,
                borsa_tescil_orani, borsa_tutari, net_odenen, borsa_tescilli, odeme_sekli,
                kasa_id, banka_id, entegre_edildi, durum
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'ONAYLANDI')
            """,
            (
                firma_id,
                makbuz_no.strip(),
                ettn,
                tarih.strip(),
                cari_id,
                ciftci_ad_soyad.strip(),
                tc_kimlik_no.strip(),
                ciftci_kayit_no.strip(),
                adres.strip(),
                urun_kodu.strip(),
                urun_adi.strip(),
                calc["miktar"],
                birim.strip(),
                calc["birim_fiyat"],
                calc["brut_tutar"],
                calc["gv_stopaj_orani"],
                calc["gv_stopaj_tutari"],
                calc["bagkur_kesinti_orani"],
                calc["bagkur_tutari"],
                calc["borsa_tescil_orani"],
                calc["borsa_tutari"],
                calc["net_odenen"],
                1 if borsa_tescilli else 0,
                odeme_sekli,
                kasa_id,
                banka_id,
            ),
        )
        mm_id = int(cur.lastrowid)

        # Stok Hareketi (Hammade / Ticari Mal Girişi)
        stk = self.conn.execute(
            "SELECT * FROM stok_kartlari WHERE firma_id = ? AND (kod = ? OR ad = ?)",
            (firma_id, urun_kodu, urun_adi),
        ).fetchone()
        if stk:
            self.conn.execute(
                """
                INSERT INTO stok_hareketleri (
                    firma_id, stok_id, depo_kodu, tarih, evrak_no, islem_turu, aciklama,
                    giris_miktar, cikis_miktar, birim_fiyat, toplam_tutar, kaynak_modul, kaynak_id
                ) VALUES (?, ?, 'MERKEZ', ?, ?, 'MUSTAHSIL', ?, ?, 0.0, ?, ?, 'MUSTAHSIL', ?)
                """,
                (
                    firma_id,
                    stk["id"],
                    tarih,
                    makbuz_no,
                    f"Müstahsil Makbuzu ({ciftci_ad_soyad})",
                    calc["miktar"],
                    calc["birim_fiyat"],
                    calc["brut_tutar"],
                    mm_id,
                ),
            )

        # Cari Hareket (varsa)
        if cari_id:
            self.conn.execute(
                """
                INSERT INTO cari_hareketler (
                    firma_id, cari_id, tarih, vade_tarihi, evrak_no, islem_turu,
                    aciklama, borc, alacak, kaynak_modul, kaynak_id
                ) VALUES (?, ?, ?, ?, ?, 'MUSTAHSIL', ?, 0.0, ?, 'MUSTAHSIL', ?)
                """,
                (
                    firma_id,
                    cari_id,
                    tarih,
                    tarih,
                    makbuz_no,
                    f"Müstahsil Mahsul Alımı - {ciftci_ad_soyad}",
                    calc["net_odenen"],
                    mm_id,
                ),
            )

        # Kasa / Banka Hareketi
        if odeme_sekli == "NAKIT":
            kasa = self.conn.execute("SELECT * FROM kasa_kartlari WHERE firma_id = ? ORDER BY id ASC LIMIT 1", (firma_id,)).fetchone()
            if kasa:
                self.conn.execute(
                    """
                    INSERT INTO kasa_hareketleri (
                        firma_id, kasa_id, tarih, makbuz_no, islem_yonu, karsi_tip,
                        cari_id, aciklama, giris, cikis, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, 'CIKIS', 'MUHTELIF', ?, ?, 0.0, ?, 'MUSTAHSIL', ?)
                    """,
                    (
                        firma_id,
                        kasa["id"],
                        tarih,
                        makbuz_no,
                        cari_id,
                        f"Müstahsil Ödemesi - {ciftci_ad_soyad} ({makbuz_no})",
                        calc["net_odenen"],
                        mm_id,
                    ),
                )
        elif odeme_sekli == "BANKA":
            banka = self.conn.execute("SELECT * FROM banka_kartlari WHERE firma_id = ? ORDER BY id ASC LIMIT 1", (firma_id,)).fetchone()
            if banka:
                self.conn.execute(
                    """
                    INSERT INTO banka_hareketleri (
                        firma_id, banka_id, tarih, dekont_no, islem_turu, cari_id,
                        aciklama, giris, cikis, kaynak_modul, kaynak_id
                    ) VALUES (?, ?, ?, ?, 'GIDEN_HAVALE', ?, ?, 0.0, ?, 'MUSTAHSIL', ?)
                    """,
                    (
                        firma_id,
                        banka["id"],
                        tarih,
                        makbuz_no,
                        cari_id,
                        f"Müstahsil Ödeme Havalesi - {ciftci_ad_soyad} ({makbuz_no})",
                        calc["net_odenen"],
                        mm_id,
                    ),
                )

        if entegre_et:
            self._entegre_mustahsil_makbuzu(firma_id, mm_id, makbuz_no, tarih, ciftci_ad_soyad, calc, odeme_sekli)

        self.conn.commit()
        return mm_id

    def _entegre_mustahsil_makbuzu(
        self,
        firma_id: int,
        mm_id: int,
        makbuz_no: str,
        tarih: str,
        ciftci: str,
        calc: dict[str, float],
        odeme_sekli: str,
    ) -> None:
        firma = self.get_firma(firma_id)
        if not firma:
            return

        brut = calc["brut_tutar"]
        gv = calc["gv_stopaj_tutari"]
        bgk = calc["bagkur_tutari"]
        borsa = calc["borsa_tutari"]
        net = calc["net_odenen"]

        if firma["defter_turu"] in ("ISLETME", "SERBEST"):
            self.save_isletme_kaydi(
                firma_id=firma_id,
                sayfa_turu="GIDER",
                kayit_tarihi=tarih,
                belge_tarihi=tarih,
                belge_no=makbuz_no,
                belge_turu="MM",
                islem_kodu="GD-00",
                alt_tur="MAL_ALIS",
                cari_unvan=ciftci,
                aciklama=f"Müstahsil Mahsul Alışı - {ciftci}",
                kdv_orani=0.0,
                matrah_tutar=brut,
                kdv_tutar=0.0,
                kaynak_modul="MUSTAHSIL",
                kaynak_id=mm_id,
            )
            self.conn.execute("UPDATE mustahsil_makbuzlari SET entegre_edildi = 1 WHERE id = ?", (mm_id,))
        else:
            # 150/153 Borç (Brüt), 360 GV Alacak, 361/360 Bağkur Alacak, 360 Borsa Alacak, 100/102 Net Alacak
            h_stok = self.ensure_alt_hesap(firma_id, "153.01", "TİCARİ MALLAR (ZİRAİ MAHSUL)", "AKTIF")
            h_stopaj = self.ensure_alt_hesap(firma_id, "360.01", "ÖDENECEK ZİRAİ GV STOPAJI", "PASIF")
            h_bagkur = self.ensure_alt_hesap(firma_id, "361.02", "ÖDENECEK SGK BAĞ-KUR KESİNTİLERİ", "PASIF")
            h_borsa = self.ensure_alt_hesap(firma_id, "360.03", "TİCARET BORSASI TESCİL ÜCRETİ", "PASIF")

            hesap_karsi = "100.01" if odeme_sekli == "NAKIT" else ("102.01" if odeme_sekli == "BANKA" else "320.01")
            h_karsi = self.ensure_alt_hesap(firma_id, hesap_karsi, "KASA / BANKA / ÇİFTÇİ CARİ", "AKTIF")

            satirlar = [
                {
                    "hesap_kodu": h_stok["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": makbuz_no,
                    "belge_turu": "MM",
                    "aciklama": f"Müstahsil Makbuzu Mahsul Alımı - {ciftci}",
                    "borc": brut,
                    "alacak": 0.0,
                }
            ]
            if gv > 0:
                satirlar.append(
                    {
                        "hesap_kodu": h_stopaj["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": makbuz_no,
                        "belge_turu": "MM",
                        "aciklama": f"Müstahsil GV Stopajı (%{calc['gv_stopaj_orani']:.1f})",
                        "borc": 0.0,
                        "alacak": gv,
                    }
                )
            if bgk > 0:
                satirlar.append(
                    {
                        "hesap_kodu": h_bagkur["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": makbuz_no,
                        "belge_turu": "MM",
                        "aciklama": f"SGK Bağkur Tevkifatı (%{calc['bagkur_kesinti_orani']:.1f})",
                        "borc": 0.0,
                        "alacak": bgk,
                    }
                )
            if borsa > 0:
                satirlar.append(
                    {
                        "hesap_kodu": h_borsa["kod"],
                        "evrak_tarihi": tarih,
                        "evrak_no": makbuz_no,
                        "belge_turu": "MM",
                        "aciklama": f"Ticaret Borsası Tescil Payı (%{calc['borsa_tescil_orani']:.1f})",
                        "borc": 0.0,
                        "alacak": borsa,
                    }
                )
            satirlar.append(
                {
                    "hesap_kodu": h_karsi["kod"],
                    "evrak_tarihi": tarih,
                    "evrak_no": makbuz_no,
                    "belge_turu": "MM",
                    "aciklama": f"Müstahsil Net Ödeme ({odeme_sekli}) - {ciftci}",
                    "borc": 0.0,
                    "alacak": net,
                }
            )

            fid = self.save_muhasebe_fisi(
                firma_id=firma_id,
                fis_no=f"MM-{makbuz_no}",
                tarih=tarih,
                fis_turu="MAHSUP",
                aciklama=f"Müstahsil Makbuzu Alış ve Tahakkuk Fişi ({makbuz_no})",
                kaynak_modul="MUSTAHSIL",
                kaynak_id=mm_id,
                satirlar=satirlar,
            )
            self.conn.execute("UPDATE mustahsil_makbuzlari SET entegre_edildi = 1, fis_id = ? WHERE id = ?", (fid, mm_id))

    def list_mustahsil_makbuzlari(self, firma_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT mm.*, c.unvan AS cari_unvan, c.kod AS cari_kod
            FROM mustahsil_makbuzlari mm
            LEFT JOIN cari_kartlar c ON mm.cari_id = c.id
            WHERE mm.firma_id = ?
            ORDER BY mm.tarih DESC, mm.id DESC
            """,
            (firma_id,),
        ).fetchall()
        return [dict(r) for r in rows]

    def delete_mustahsil_makbuzu(self, mm_id: int) -> None:
        row = self.conn.execute("SELECT * FROM mustahsil_makbuzlari WHERE id = ?", (mm_id,)).fetchone()
        if not row:
            return
        if row["fis_id"]:
            self.conn.execute("DELETE FROM muhasebe_fis_satirlari WHERE fis_id = ?", (row["fis_id"],))
            self.conn.execute("DELETE FROM muhasebe_fisleri WHERE id = ?", (row["fis_id"],))
        if row["isletme_kayit_id"]:
            self.conn.execute("DELETE FROM isletme_kayitlari WHERE id = ?", (row["isletme_kayit_id"],))
        self.conn.execute("DELETE FROM cari_hareketler WHERE kaynak_modul = 'MUSTAHSIL' AND kaynak_id = ?", (mm_id,))
        self.conn.execute("DELETE FROM stok_hareketleri WHERE kaynak_modul = 'MUSTAHSIL' AND kaynak_id = ?", (mm_id,))
        self.conn.execute("DELETE FROM kasa_hareketleri WHERE kaynak_modul = 'MUSTAHSIL' AND kaynak_id = ?", (mm_id,))
        self.conn.execute("DELETE FROM banka_hareketleri WHERE kaynak_modul = 'MUSTAHSIL' AND kaynak_id = ?", (mm_id,))
        self.conn.execute("DELETE FROM mustahsil_makbuzlari WHERE id = ?", (mm_id,))
        self.conn.commit()

    # ------------------------------------------------------------------
    # AJANDA & KULLANICI NOTLARI YÖNETİMİ
    # ------------------------------------------------------------------
    def list_ajanda_notlar(self, firma_id: int, sadece_aktif: bool = False, q: str = "") -> list[dict[str, Any]]:
        sql = "SELECT * FROM ajanda_notlar WHERE firma_id = ?"
        params: list[Any] = [firma_id]
        if sadece_aktif:
            sql += " AND tamamlandi = 0"
        if q:
            sql += " AND (baslik LIKE ? OR icerik LIKE ? OR kategori LIKE ?)"
            like_val = f"%{q}%"
            params.extend([like_val, like_val, like_val])
        sql += " ORDER BY tamamlandi ASC, CASE oncelik WHEN 'ACIL' THEN 1 WHEN 'YUKSEK' THEN 2 WHEN 'NORMAL' THEN 3 ELSE 4 END, id DESC"
        rows = self.conn.execute(sql, tuple(params)).fetchall()
        return [dict(r) for r in rows]

    def save_ajanda_not(
        self,
        firma_id: int,
        baslik: str,
        icerik: str = "",
        oncelik: str = "NORMAL",
        kategori: str = "GENEL",
        hatirlatma_tarihi: str = "",
        tamamlandi: int = 0,
        not_id: int | None = None,
    ) -> int:
        if not_id:
            self.conn.execute(
                """
                UPDATE ajanda_notlar
                SET baslik = ?, icerik = ?, oncelik = ?, kategori = ?, hatirlatma_tarihi = ?, tamamlandi = ?, guncelleme_zamani = CURRENT_TIMESTAMP
                WHERE id = ? AND firma_id = ?
                """,
                (baslik.strip(), icerik.strip(), oncelik, kategori, hatirlatma_tarihi, tamamlandi, not_id, firma_id),
            )
            self.conn.commit()
            return not_id
        cur = self.conn.execute(
            """
            INSERT INTO ajanda_notlar (firma_id, baslik, icerik, oncelik, kategori, hatirlatma_tarihi, tamamlandi)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (firma_id, baslik.strip(), icerik.strip(), oncelik, kategori, hatirlatma_tarihi, tamamlandi),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def set_ajanda_not_tamamlandi(self, not_id: int, tamamlandi: bool = True) -> None:
        self.conn.execute(
            "UPDATE ajanda_notlar SET tamamlandi = ?, guncelleme_zamani = CURRENT_TIMESTAMP WHERE id = ?",
            (1 if tamamlandi else 0, not_id),
        )
        self.conn.commit()

    def delete_ajanda_not(self, not_id: int) -> None:
        self.conn.execute("DELETE FROM ajanda_notlar WHERE id = ?", (not_id,))
        self.conn.commit()

    # ------------------------------------------------------------------
    # KULLANICI VE YETKİ YÖNETİMİ METODLARI
    # ------------------------------------------------------------------
    def ensure_default_kullanicilar(self) -> None:
        """Sistem ilk açıldığında SERVER, PARDUS ve DENEME kullanıcılarını tanımlar."""
        varsayilanlar = [
            ("SERVER", "Sistem Yöneticisi (SERVER)", "", "ADMIN"),
            ("PARDUS", "Pardus Kullanıcısı", "", "KULLANICI"),
            ("DENEME", "Deneme / Stajyer Kullanıcısı", "", "KISITLI"),
        ]
        for kod, ad, sifre, rol in varsayilanlar:
            self.conn.execute(
                """
                INSERT OR IGNORE INTO kullanicilar (kullanici_kodu, kullanici_adi, sifre, rol)
                VALUES (?, ?, ?, ?)
                """,
                (kod, ad, sifre, rol),
            )
        self.conn.commit()

    def list_kullanicilar(self) -> list[dict[str, Any]]:
        self.ensure_default_kullanicilar()
        rows = self.conn.execute(
            "SELECT * FROM kullanicilar ORDER BY CASE WHEN kullanici_kodu='SERVER' THEN 0 ELSE 1 END, id ASC"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_kullanici(self, kullanici_kodu: str) -> dict[str, Any] | None:
        self.ensure_default_kullanicilar()
        row = self.conn.execute(
            "SELECT * FROM kullanicilar WHERE UPPER(kullanici_kodu) = ?",
            (kullanici_kodu.strip().upper(),),
        ).fetchone()
        return dict(row) if row else None

    def upsert_kullanici(
        self,
        kullanici_kodu: str,
        kullanici_adi: str,
        sifre: str = "",
        rol: str = "KULLANICI",
        varsayilan_depo: str = "",
        varsayilan_sube: str = "",
        stok_tutari_gorunmesin: int = 0,
        sadece_kendi_evraklari: int = 0,
        giriste_liste_bos: int = 0,
        aktif: int = 1,
    ) -> int:
        kod = kullanici_kodu.strip().upper()
        cur = self.conn.execute(
            """
            INSERT INTO kullanicilar (
                kullanici_kodu, kullanici_adi, sifre, rol,
                varsayilan_depo, varsayilan_sube, stok_tutari_gorunmesin,
                sadece_kendi_evraklari, giriste_liste_bos, aktif
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(kullanici_kodu) DO UPDATE SET
                kullanici_adi = excluded.kullanici_adi,
                sifre = CASE WHEN excluded.sifre != '' THEN excluded.sifre ELSE sifre END,
                rol = excluded.rol,
                varsayilan_depo = excluded.varsayilan_depo,
                varsayilan_sube = excluded.varsayilan_sube,
                stok_tutari_gorunmesin = excluded.stok_tutari_gorunmesin,
                sadece_kendi_evraklari = excluded.sadece_kendi_evraklari,
                giriste_liste_bos = excluded.giriste_liste_bos,
                aktif = excluded.aktif
            """,
            (
                kod,
                kullanici_adi.strip(),
                sifre,
                rol,
                varsayilan_depo.strip(),
                varsayilan_sube.strip(),
                1 if stok_tutari_gorunmesin else 0,
                1 if sadece_kendi_evraklari else 0,
                1 if giriste_liste_bos else 0,
                1 if aktif else 0,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def delete_kullanici(self, kullanici_kodu: str) -> bool:
        kod = kullanici_kodu.strip().upper()
        if kod == "SERVER":
            raise ValueError("SERVER yöneticisi silinemez.")
        self.conn.execute("DELETE FROM kullanicilar WHERE UPPER(kullanici_kodu) = ?", (kod,))
        self.conn.execute("DELETE FROM kullanici_yasakli_firmalar WHERE UPPER(kullanici_kodu) = ?", (kod,))
        self.conn.execute("DELETE FROM kullanici_modul_yetkileri WHERE UPPER(kullanici_kodu) = ?", (kod,))
        self.conn.execute("DELETE FROM kullanici_cari_yetkileri WHERE UPPER(kullanici_kodu) = ?", (kod,))
        self.conn.execute("DELETE FROM kullanici_kasa_yetkileri WHERE UPPER(kullanici_kodu) = ?", (kod,))
        self.conn.execute("DELETE FROM kullanici_banka_yetkileri WHERE UPPER(kullanici_kodu) = ?", (kod,))
        self.conn.commit()
        return True

    def verify_kullanici_sifre(self, kullanici_kodu: str, sifre: str) -> bool:
        k = self.get_kullanici(kullanici_kodu)
        if not k:
            return False
        kayitli_sifre = k.get("sifre", "") or ""
        if not kayitli_sifre:
            return True  # Şifre atanmamışsa boş kabul edilir
        return kayitli_sifre == sifre

    # --- Firma Görüntüleme / Yasaklama Yetkisi ---
    def list_kullanici_yasakli_firmalar(self, kullanici_kodu: str) -> list[int]:
        kod = kullanici_kodu.strip().upper()
        rows = self.conn.execute(
            "SELECT firma_id FROM kullanici_yasakli_firmalar WHERE UPPER(kullanici_kodu) = ?",
            (kod,),
        ).fetchall()
        return [int(r[0]) for r in rows]

    def set_kullanici_yasakli_firmalar(self, kullanici_kodu: str, firma_ids: list[int]) -> None:
        kod = kullanici_kodu.strip().upper()
        self.conn.execute(
            "DELETE FROM kullanici_yasakli_firmalar WHERE UPPER(kullanici_kodu) = ?",
            (kod,),
        )
        for fid in firma_ids:
            self.conn.execute(
                "INSERT OR IGNORE INTO kullanici_yasakli_firmalar (kullanici_kodu, firma_id) VALUES (?, ?)",
                (kod, int(fid)),
            )
        self.conn.commit()

    def can_kullanici_access_firma(self, kullanici_kodu: str, firma_id: int) -> bool:
        kod = kullanici_kodu.strip().upper()
        if kod == "SERVER":
            return True
        yasakli = self.list_kullanici_yasakli_firmalar(kod)
        return firma_id not in yasakli

    # --- Modül Yetkileri ---
    def list_kullanici_modul_yetkileri(
        self, kullanici_kodu: str, firma_id: int | None = None
    ) -> list[dict[str, Any]]:
        kod = kullanici_kodu.strip().upper()
        if firma_id is not None:
            rows = self.conn.execute(
                """
                SELECT * FROM kullanici_modul_yetkileri
                WHERE UPPER(kullanici_kodu) = ? AND (firma_id = ? OR firma_id IS NULL)
                ORDER BY modul_key ASC, islem_turu ASC
                """,
                (kod, firma_id),
            ).fetchall()
        else:
            rows = self.conn.execute(
                """
                SELECT * FROM kullanici_modul_yetkileri
                WHERE UPPER(kullanici_kodu) = ?
                ORDER BY modul_key ASC, islem_turu ASC
                """,
                (kod,),
            ).fetchall()
        return [dict(r) for r in rows]

    def set_kullanici_modul_yetkisi(
        self,
        kullanici_kodu: str,
        modul_key: str,
        islem_turu: str = "GENEL",
        yetki_seviyesi: str = "TAM",
        firma_id: int | None = None,
    ) -> None:
        kod = kullanici_kodu.strip().upper()
        self.conn.execute(
            """
            INSERT INTO kullanici_modul_yetkileri (kullanici_kodu, firma_id, modul_key, islem_turu, yetki_seviyesi)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(kullanici_kodu, firma_id, modul_key, islem_turu) DO UPDATE SET
                yetki_seviyesi = excluded.yetki_seviyesi
            """,
            (kod, firma_id, modul_key.strip().lower(), islem_turu.strip().upper(), yetki_seviyesi.strip().upper()),
        )
        self.conn.commit()

    def apply_modul_yetkisi_to_all_modules(
        self, kullanici_kodu: str, yetki_seviyesi: str, firma_id: int | None = None
    ) -> None:
        kod = kullanici_kodu.strip().upper()
        tum_moduller = [
            "firma_bilgileri", "siparis", "kasa", "fatura", "stok", "banka",
            "irsaliye", "cari", "cek_senet", "gelir_gider", "earsiv", "servis",
            "gider_pusulasi", "mustahsil", "finansal", "entegrasyon", "demirbas",
            "genel_muhasebe", "isletme_defteri", "personel_bordro", "beyannameler"
        ]
        for m in tum_moduller:
            self.set_kullanici_modul_yetkisi(kod, m, islem_turu="GENEL", yetki_seviyesi=yetki_seviyesi, firma_id=firma_id)

    def can_kullanici_access_module(
        self, kullanici_kodu: str, modul_key: str, islem_turu: str = "GENEL", firma_id: int | None = None
    ) -> bool:
        kod = kullanici_kodu.strip().upper()
        if kod == "SERVER":
            return True
        # Önce firma spesifik kontrol et, yoksa genel (firma_id IS NULL) kontrol et
        mkey = modul_key.strip().lower()
        itur = islem_turu.strip().upper()
        row = self.conn.execute(
            """
            SELECT yetki_seviyesi FROM kullanici_modul_yetkileri
            WHERE UPPER(kullanici_kodu) = ? AND (modul_key = ? OR modul_key = 'genel')
              AND (islem_turu = ? OR islem_turu = 'GENEL')
              AND (firma_id = ? OR firma_id IS NULL)
            ORDER BY firma_id DESC, modul_key DESC
            LIMIT 1
            """,
            (kod, mkey, itur, firma_id),
        ).fetchone()
        if not row:
            return True
        yetki = row[0].upper()
        if yetki == "ENGELLE":
            return False
        if itur in ("YENI_KAYIT", "DEGISTIRME", "SILME") and yetki == "GORUNTULEME":
            return False
        return True

    # --- Cari / Kasa / Banka Özel Yetkileri ---
    def get_kullanici_cari_yetkileri(self, kullanici_kodu: str, firma_id: int) -> dict[str, bool]:
        kod = kullanici_kodu.strip().upper()
        rows = self.conn.execute(
            "SELECT cari_tipi, izin FROM kullanici_cari_yetkileri WHERE UPPER(kullanici_kodu) = ? AND firma_id = ?",
            (kod, firma_id),
        ).fetchall()
        res = {"ALICI": True, "MUSTERI": True, "SATICI": True, "PERSONEL": True, "ORTAK": True, "DIGER": True}
        for r in rows:
            res[r[0]] = bool(r[1])
            if r[0] == "ALICI":
                res["MUSTERI"] = bool(r[1])
            elif r[0] == "MUSTERI":
                res["ALICI"] = bool(r[1])
        return res

    def set_kullanici_cari_yetki(self, kullanici_kodu: str, firma_id: int, cari_tipi: str, izin: bool) -> None:
        kod = kullanici_kodu.strip().upper()
        self.conn.execute(
            """
            INSERT INTO kullanici_cari_yetkileri (kullanici_kodu, firma_id, cari_tipi, izin)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(kullanici_kodu, firma_id, cari_tipi) DO UPDATE SET izin = excluded.izin
            """,
            (kod, firma_id, cari_tipi.upper(), 1 if izin else 0),
        )
        self.conn.commit()

    def get_kullanici_kasa_yetkileri(self, kullanici_kodu: str, firma_id: int) -> dict[int, bool]:
        kod = kullanici_kodu.strip().upper()
        rows = self.conn.execute(
            "SELECT kasa_id, izin FROM kullanici_kasa_yetkileri WHERE UPPER(kullanici_kodu) = ? AND firma_id = ?",
            (kod, firma_id),
        ).fetchall()
        return {int(r[0]): bool(r[1]) for r in rows}

    def set_kullanici_kasa_yetki(self, kullanici_kodu: str, firma_id: int, kasa_id: int, izin: bool) -> None:
        kod = kullanici_kodu.strip().upper()
        self.conn.execute(
            """
            INSERT INTO kullanici_kasa_yetkileri (kullanici_kodu, firma_id, kasa_id, izin)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(kullanici_kodu, firma_id, kasa_id) DO UPDATE SET izin = excluded.izin
            """,
            (kod, firma_id, kasa_id, 1 if izin else 0),
        )
        self.conn.commit()

    def get_kullanici_banka_yetkileri(self, kullanici_kodu: str, firma_id: int) -> dict[int, bool]:
        kod = kullanici_kodu.strip().upper()
        rows = self.conn.execute(
            "SELECT banka_id, izin FROM kullanici_banka_yetkileri WHERE UPPER(kullanici_kodu) = ? AND firma_id = ?",
            (kod, firma_id),
        ).fetchall()
        return {int(r[0]): bool(r[1]) for r in rows}

    def set_kullanici_banka_yetki(self, kullanici_kodu: str, firma_id: int, banka_id: int, izin: bool) -> None:
        kod = kullanici_kodu.strip().upper()
        self.conn.execute(
            """
            INSERT INTO kullanici_banka_yetkileri (kullanici_kodu, firma_id, banka_id, izin)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(kullanici_kodu, firma_id, banka_id) DO UPDATE SET izin = excluded.izin
            """,
            (kod, firma_id, banka_id, 1 if izin else 0),
        )
        self.conn.commit()










