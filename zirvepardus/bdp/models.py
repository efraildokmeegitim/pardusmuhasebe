"""BDP eğitim simülatörünün taslak veri modelleri ve paketleme yöneticisi."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import date, datetime
import json
import logging
import os
from pathlib import Path
import random
import re
from typing import Any
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape, quoteattr

from zirvepardus.db.repository import Repository
from zirvepardus.edonusum.models import EDonusumManager

logger = logging.getLogger(__name__)

_VARSAYILAN_BEYANNAME_TURLERI: dict[str, dict[str, str]] = {
    "KDV1": {
        "ad": "Katma Değer Vergisi Beyannamesi 1",
        "kod": "KDV1",
        "versiyon": "KDV1_40",
        "donem_tip": "AYLIK",
    },
    "KDV2": {
        "ad": "Katma Değer Vergisi Beyannamesi 2 (Tevkifat)",
        "kod": "KDV2",
        "versiyon": "KDV2_12",
        "donem_tip": "AYLIK",
    },
    "MUHSGK": {
        "ad": "Muhtasar ve Prim Hizmet Beyannamesi (Vergi + SGK)",
        "kod": "MUHSGK",
        "versiyon": "MUHSGK_7",
        "donem_tip": "AYLIK",
    },
    "GECICI_GELIR": {
        "ad": "Geçici Vergi Beyannamesi (Gelir Geçici)",
        "kod": "GECICI_GELIR",
        "versiyon": "GECICI_28",
        "donem_tip": "CEYREK",
    },
    "GECICI_KURUM": {
        "ad": "Geçici Vergi Beyannamesi (Kurum Geçici)",
        "kod": "GECICI_KURUM",
        "versiyon": "GECICI_28",
        "donem_tip": "CEYREK",
    },
    "KURUMLAR": {
        "ad": "Kurumlar Vergisi Beyannamesi",
        "kod": "KURUMLAR",
        "versiyon": "KV_18",
        "donem_tip": "YILLIK",
    },
    "YILLIK_GELIR": {
        "ad": "Yıllık Gelir Vergisi Beyannamesi",
        "kod": "YILLIK_GELIR",
        "versiyon": "GV_24",
        "donem_tip": "YILLIK",
    },
    "FORM_BA": {
        "ad": "Form Ba (Mal ve Hizmet Alımları)",
        "kod": "FORM_BA",
        "versiyon": "BA_11",
        "donem_tip": "AYLIK",
    },
    "FORM_BS": {
        "ad": "Form Bs (Mal ve Hizmet Satışları)",
        "kod": "FORM_BS",
        "versiyon": "BS_11",
        "donem_tip": "AYLIK",
    },
    "DAMGA": {
        "ad": "Damga Vergisi Beyannamesi",
        "kod": "DAMGA",
        "versiyon": "DAMGA_9",
        "donem_tip": "AYLIK",
    },
}

_YILLIK_BEYANNAME_KODLARI = {"GELIR", "GELIR67", "GMSI", "KURUMLAR"}
_CEYREKLIK_BEYANNAME_KODLARI = {"GGECICI", "KGECICI"}


def _beyanname_katalog_yollari() -> list[Path]:
    yollar = [
        Path(os.environ["GIB_BDP_DIR"]) / "gecerliBeyannameler.xml"
        if os.environ.get("GIB_BDP_DIR")
        else None,
        Path("/opt/ebyn/gecerliBeyannameler.xml"),
        Path(__file__).resolve().parents[2] / "ebyn" / "gecerliBeyannameler.xml",
        Path.home() / ".ebyn" / "gecerliBeyannameler.xml",
    ]
    return [yol for yol in yollar if yol is not None]


def yukle_beyanname_turleri(katalog_yollari: list[Path] | None = None) -> dict[str, dict[str, str]]:
    """GİB kataloğundaki yürürlükteki beyanname türlerini okur."""
    for katalog in katalog_yollari or _beyanname_katalog_yollari():
        if not katalog.is_file():
            continue
        try:
            root = ET.parse(katalog).getroot()
            turler: dict[str, dict[str, str]] = {}
            for kayit in root.findall("beyanname"):
                kod = (kayit.findtext("kod") or "").strip()
                versiyon = (kayit.findtext("versiyon") or "").strip()
                ad = (kayit.findtext("adi") or "").strip()
                yayim = (kayit.findtext("yayimTarihi") or "").strip()
                kaldirilis = (kayit.findtext("kaldirilisTarihi") or "").strip()
                if not kod or not versiyon or not ad:
                    continue
                if yayim:
                    try:
                        if datetime.strptime(yayim, "%d.%m.%Y").date() > date.today():
                            continue
                    except ValueError:
                        continue
                if kaldirilis:
                    try:
                        if datetime.strptime(kaldirilis, "%d.%m.%Y").date() < date.today():
                            continue
                    except ValueError:
                        continue

                mevcut = turler.get(kod)
                if mevcut and int(versiyon) <= int(mevcut["versiyon"]):
                    continue
                if kod in _YILLIK_BEYANNAME_KODLARI:
                    donem_tip = "YILLIK"
                elif kod in _CEYREKLIK_BEYANNAME_KODLARI:
                    donem_tip = "CEYREK"
                else:
                    donem_tip = "AYLIK"
                turler[kod] = {
                    "kod": kod,
                    "ad": ad,
                    "versiyon": versiyon,
                    "donem_tip": donem_tip,
                }
            if turler:
                return dict(sorted(turler.items()))
        except (ET.ParseError, OSError, ValueError) as exc:
            logger.warning("Beyanname kataloğu okunamadı (%s): %s", katalog, exc)
    return dict(_VARSAYILAN_BEYANNAME_TURLERI)


BEYANNAME_TURLERI: dict[str, dict[str, str]] = yukle_beyanname_turleri()


def yukle_beyanname_kod_listeleri(
    beyan_turu: str,
    versiyon: str,
    katalog_dizinleri: list[Path | None] | None = None,
) -> dict[str, list[dict[str, str]]]:
    """Beyanname türü ve sürümüne ait GİB kontrollü seçim listelerini okur."""
    dizinler = katalog_dizinleri if katalog_dizinleri is not None else [
        Path(os.environ["GIB_BDP_DIR"]) if os.environ.get("GIB_BDP_DIR") else None,
        Path("/opt/ebyn"),
        Path(__file__).resolve().parents[2] / "ebyn",
        Path.home() / ".ebyn",
    ]
    dosya_adi = f"{beyan_turu}_{versiyon}_Kodlar.xml"
    for dizin in dizinler:
        if dizin is None:
            continue
        dosya = dizin / dosya_adi
        if not dosya.is_file():
            continue
        try:
            root = ET.parse(dosya).getroot()
            listeler: dict[str, list[dict[str, str]]] = {}
            for grup in root:
                kayitlar: list[dict[str, str]] = []
                for oge in grup:
                    alanlar = {
                        alan.tag: (alan.text or "").strip()
                        for alan in oge.iter()
                        if alan is not oge and len(alan) == 0
                    }
                    if alanlar:
                        kayitlar.append(alanlar)
                if kayitlar:
                    listeler[grup.tag] = kayitlar
            return listeler
        except (ET.ParseError, OSError) as exc:
            logger.warning("Beyanname kod listesi okunamadı (%s): %s", dosya, exc)
    return {}


@dataclass
class BdpDeclaration:
    """Tek bir BDP beyanname veri modeli."""

    id: int = 0
    firma_id: int = 1
    beyan_turu: str = "KDV1"
    versiyon: str = "KDV1_40"
    donem_yil: int = 2026
    donem_ay: int = 1
    donem_ceyrek: int = 1
    donem_tip: str = "AYLIK"

    # İdari & Mükellef Bilgileri
    vergi_dairesi: str = "Kızılbey Vergi Dairesi"
    vergi_no: str = "1234567890"
    tc_kimlik_no: str = ""
    unvan: str = "EĞİTİM TİCARET A.Ş."
    ad: str = ""
    ticaret_sicil_no: str = "123456"
    eposta: str = "muhasebe@egitim.com.tr"
    telefon: str = "0312 123 45 67"

    # Düzenleyen SMMM / YMM Bilgileri
    duzenleyen_ad_soyad: str = "SMMM MUSTAFA YILMAZ"
    duzenleyen_vkn: str = "9876543210"
    duzenleyen_oda_sicil: str = "06/12345"
    duzenleyen_eposta: str = "smmm.mustafa@smmm.org.tr"
    duzenleyen_tel: str = "0532 987 65 43"

    # Sayısal & Tablo Verileri
    matrah_data: dict[str, Any] = field(default_factory=dict)
    indirim_data: dict[str, Any] = field(default_factory=dict)
    sonuc_data: dict[str, Any] = field(default_factory=dict)
    ekler_data: list[dict[str, Any]] = field(default_factory=list)
    # Resmî BDP form arayüzündeki (sekme/alan) girilen değerler: {alan_yolu: değer}
    resmi_form: dict[str, Any] = field(default_factory=dict)

    durum: str = "TASLAK"  # TASLAK, KAYDEDILDI, PAKETLENDI, GONDERILDI
    olusturma_tarihi: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    dosya_adi: str = ""

    def validate_local(self) -> list[str]:
        """Simülatör için temel alan kontrollerini yapar; GİB şematronu değildir."""
        hatalar = []

        # 1. Kimlik ve Vergi No Kontrolü
        vkn = (self.vergi_no or "").strip()
        tckn = (self.tc_kimlik_no or "").strip()
        if not vkn and not tckn:
            hatalar.append("Mükellefe ait Vergi Kimlik No (10 hane) veya T.C. Kimlik No (11 hane) girilmelidir.")
        elif vkn and len(vkn) != 10:
            hatalar.append(f"Vergi Kimlik Numarası 10 haneli olmalıdır. (Girilen: {vkn} - {len(vkn)} hane)")
        elif tckn and len(tckn) != 11:
            hatalar.append(f"T.C. Kimlik Numarası 11 haneli olmalıdır. (Girilen: {tckn} - {len(tckn)} hane)")

        # 2. Vergi Dairesi Kontrolü
        if not (self.vergi_dairesi or "").strip():
            hatalar.append("Bağlı bulunulan Vergi Dairesi Müdürlüğü seçilmelidir.")

        # 3. Unvan Kontrolü
        if not (self.unvan or "").strip() and not (self.ad or "").strip():
            hatalar.append("Mükellef Unvanı veya Adı-Soyadı boş bırakılamaz.")

        # 4. Düzenleyen Bilgileri Kontrolü
        if not (self.duzenleyen_ad_soyad or "").strip():
            hatalar.append("Beyannameyi düzenleyen Meslek Mensubu (SMMM/YMM) adı girilmelidir.")

        # 5. Dönem Kontrolü
        if self.donem_yil < 2020 or self.donem_yil > 2035:
            hatalar.append(f"Geçersiz beyanname yılı: {self.donem_yil}")
        if self.donem_tip == "AYLIK" and (self.donem_ay < 1 or self.donem_ay > 12):
            hatalar.append(f"Geçersiz beyanname ayı: {self.donem_ay}")

        # 6. KDV-1 ve Beyan Türü Özel Kontrolleri
        if self.beyan_turu == "KDV1":
            toplam_matrah = float(self.matrah_data.get("toplam_matrah", 0.0))
            if toplam_matrah < 0:
                hatalar.append("KDV Matrahı negatif değer içeremez.")

        return hatalar

    def validate_sematron(self) -> list[str]:
        """Eski API uyumluluğu; resmî GİB şematron doğrulaması yapmaz."""
        return self.validate_local()

    def calculate_results(self) -> None:
        """Beyanname türüne göre sonuç hesaplarını otomatik hesaplar."""
        if self.beyan_turu == "KDV1":
            m20 = float(self.matrah_data.get("matrah_20", 0.0))
            m10 = float(self.matrah_data.get("matrah_10", 0.0))
            m1 = float(self.matrah_data.get("matrah_1", 0.0))

            k20 = round(m20 * 0.20, 2)
            k10 = round(m10 * 0.10, 2)
            k1 = round(m1 * 0.01, 2)

            self.matrah_data["kdv_20"] = k20
            self.matrah_data["kdv_10"] = k10
            self.matrah_data["kdv_1"] = k1

            toplam_matrah = m20 + m10 + m1
            hesaplanan_kdv = k20 + k10 + k1
            self.matrah_data["toplam_matrah"] = toplam_matrah
            self.matrah_data["hesaplanan_kdv"] = hesaplanan_kdv

            onceki_devir = float(self.indirim_data.get("onceki_devir", 0.0))
            bu_donem_indir = float(self.indirim_data.get("bu_donem_indirilecek", 0.0))
            toplam_indirim = onceki_devir + bu_donem_indir
            self.indirim_data["toplam_indirim"] = toplam_indirim

            fark = hesaplanan_kdv - toplam_indirim
            damga = 584.20  # 2026 Beyanname Damga Vergisi

            if fark > 0:
                odenecek_kdv = fark
                devreden_kdv = 0.0
            else:
                odenecek_kdv = 0.0
                devreden_kdv = abs(fark)

            self.sonuc_data["hesaplanan_kdv"] = hesaplanan_kdv
            self.sonuc_data["toplam_indirim"] = toplam_indirim
            self.sonuc_data["odenecek_vergi"] = odenecek_kdv
            self.sonuc_data["devreden_vergi"] = devreden_kdv
            self.sonuc_data["damga_vergisi"] = damga
            self.sonuc_data["toplam_tahakkuk"] = odenecek_kdv + damga

        elif self.beyan_turu == "MUHSGK":
            isci_sayisi = int(self.matrah_data.get("calisan_sayisi", 1))
            brut_ucret = float(self.matrah_data.get("brut_ucret", 26005.50 * isci_sayisi))
            gv_stopaj = float(self.matrah_data.get("gelir_vergisi_stopaji", brut_ucret * 0.15))
            dv_stopaj = float(self.matrah_data.get("damga_vergisi_stopaji", brut_ucret * 0.00759))

            sgk_pek = brut_ucret
            sgk_isci = round(sgk_pek * 0.14, 2)
            sgk_isveren = round(sgk_pek * 0.205, 2)
            hazine_5510 = round(sgk_pek * 0.05, 2)
            net_sgk = round(sgk_isci + sgk_isveren - hazine_5510, 2)

            damga = 584.20
            vergi_toplam = gv_stopaj + dv_stopaj

            self.matrah_data["brut_ucret"] = brut_ucret
            self.matrah_data["gelir_vergisi_stopaji"] = gv_stopaj
            self.matrah_data["damga_vergisi_stopaji"] = dv_stopaj
            self.matrah_data["sgk_pek"] = sgk_pek
            self.matrah_data["net_sgk"] = net_sgk

            self.sonuc_data["odenecek_vergi"] = vergi_toplam
            self.sonuc_data["odenecek_sgk"] = net_sgk
            self.sonuc_data["damga_vergisi"] = damga
            self.sonuc_data["toplam_tahakkuk"] = vergi_toplam + net_sgk + damga

        elif self.beyan_turu in ("GGECICI", "KGECICI", "GECICI_GELIR", "GECICI_KURUM", "KURUMLAR"):
            ticari_kar = float(self.matrah_data.get("ticari_kar", 0.0))
            kkeg = float(self.matrah_data.get("kkeg", 0.0))
            gecmis_zarar = float(self.indirim_data.get("gecmis_yil_zarari", 0.0))

            matrah = max(0.0, ticari_kar + kkeg - gecmis_zarar)
            oran = 0.20 if self.beyan_turu in ("GGECICI", "GECICI_GELIR") else 0.25
            hesaplanan_vergi = round(matrah * oran, 2)
            mahsup_edilecek = float(self.indirim_data.get("mahsup_edilecek_tevkifat", 0.0))

            odenecek_vergi = max(0.0, hesaplanan_vergi - mahsup_edilecek)
            damga = 584.20

            self.matrah_data["matrah"] = matrah
            self.sonuc_data["hesaplanan_vergi"] = hesaplanan_vergi
            self.sonuc_data["odenecek_vergi"] = odenecek_vergi
            self.sonuc_data["damga_vergisi"] = damga
            self.sonuc_data["toplam_tahakkuk"] = odenecek_vergi + damga

    def to_xml(self) -> str:
        """Gönderime hazır olmayan eğitim simülatörü taslak XML'i üretir."""
        self.calculate_results()
        if self.donem_tip == "AYLIK":
            donem_str = f"{self.donem_ay:02d}"
        elif self.donem_tip == "CEYREK":
            donem_str = f"Q{self.donem_ceyrek}"
        else:
            donem_str = str(self.donem_yil)

        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<ebeyanname:Beyanname xmlns:ebeyanname="http://www.gelirler.gov.tr/ebeyanname" kod={quoteattr(self.beyan_turu)} versiyon={quoteattr(self.versiyon)}>
  <GenelBilgiler>
    <VergiDairesi>{escape(self.vergi_dairesi)}</VergiDairesi>
    <Donem yil="{self.donem_yil}" deger="{donem_str}" tip="{self.donem_tip}"/>
    <Mukellef vergiKimlikNo={quoteattr(self.vergi_no)} tcKimlikNo={quoteattr(self.tc_kimlik_no)} unvan={quoteattr(self.unvan)} ad={quoteattr(self.ad)}/>
    <Duzenleyen adSoyad={quoteattr(self.duzenleyen_ad_soyad)} vergiKimlikNo={quoteattr(self.duzenleyen_vkn)} odaSicilNo={quoteattr(self.duzenleyen_oda_sicil)}/>
  </GenelBilgiler>
"""

        if self.beyan_turu == "KDV1":
            xml += f"""  <MatrahBildirimi>
    <Oran20 matrah="{self.matrah_data.get('matrah_20', 0.0):.2f}" vergi="{self.matrah_data.get('kdv_20', 0.0):.2f}"/>
    <Oran10 matrah="{self.matrah_data.get('matrah_10', 0.0):.2f}" vergi="{self.matrah_data.get('kdv_10', 0.0):.2f}"/>
    <Oran1 matrah="{self.matrah_data.get('matrah_1', 0.0):.2f}" vergi="{self.matrah_data.get('kdv_1', 0.0):.2f}"/>
    <ToplamMatrah>{self.matrah_data.get('toplam_matrah', 0.0):.2f}</ToplamMatrah>
    <HesaplananKdv>{self.matrah_data.get('hesaplanan_kdv', 0.0):.2f}</HesaplananKdv>
  </MatrahBildirimi>
  <Indirimler>
    <OncekiDonemDevredenKdv>{self.indirim_data.get('onceki_devir', 0.0):.2f}</OncekiDonemDevredenKdv>
    <BuDonemIndirilecekKdv>{self.indirim_data.get('bu_donem_indirilecek', 0.0):.2f}</BuDonemIndirilecekKdv>
    <ToplamIndirim>{self.indirim_data.get('toplam_indirim', 0.0):.2f}</ToplamIndirim>
  </Indirimler>
  <SonucHesaplari>
    <OdenecekKdv>{self.sonuc_data.get('odenecek_vergi', 0.0):.2f}</OdenecekKdv>
    <SonrakiDonemeDevredenKdv>{self.sonuc_data.get('devreden_vergi', 0.0):.2f}</SonrakiDonemeDevredenKdv>
    <DamgaVergisi>{self.sonuc_data.get('damga_vergisi', 584.20):.2f}</DamgaVergisi>
  </SonucHesaplari>
"""
        elif self.beyan_turu == "MUHSGK":
            xml += f"""  <MuhtasarVePrimHizmetBildirimi>
    <CalisanSayisi>{self.matrah_data.get('calisan_sayisi', 1)}</CalisanSayisi>
    <BrutUcretler>{self.matrah_data.get('brut_ucret', 0.0):.2f}</BrutUcretler>
    <GelirVergisiTevkifati>{self.matrah_data.get('gelir_vergisi_stopaji', 0.0):.2f}</GelirVergisiTevkifati>
    <DamgaVergisiTevkifati>{self.matrah_data.get('damga_vergisi_stopaji', 0.0):.2f}</DamgaVergisiTevkifati>
    <SgkPrimMatrahi>{self.matrah_data.get('sgk_pek', 0.0):.2f}</SgkPrimMatrahi>
    <SgkOdenecekPrim>{self.matrah_data.get('net_sgk', 0.0):.2f}</SgkOdenecekPrim>
    <DamgaVergisi>{self.sonuc_data.get('damga_vergisi', 584.20):.2f}</DamgaVergisi>
  </MuhtasarVePrimHizmetBildirimi>
"""
        else:
            xml += "  <TaslakAlanlari>\n"
            for grup, alanlar in (
                ("Matrah", self.matrah_data),
                ("IndirimMahsup", self.indirim_data),
                ("Sonuc", self.sonuc_data),
            ):
                xml += f"    <Grup ad={quoteattr(grup)}>\n"
                for key, value in alanlar.items():
                    deger = json.dumps(value, ensure_ascii=False)
                    xml += f"      <Alan anahtar={quoteattr(str(key))}>{escape(deger)}</Alan>\n"
                xml += "    </Grup>\n"
            for index, ek in enumerate(self.ekler_data):
                xml += f"    <Ek index={quoteattr(str(index + 1))}>{escape(json.dumps(ek, ensure_ascii=False))}</Ek>\n"
            xml += "  </TaslakAlanlari>\n"

        if self.ekler_data and self.beyan_turu in {"KDV1", "MUHSGK"}:
            xml += "  <TaslakEkler>\n"
            for index, ek in enumerate(self.ekler_data):
                xml += f"    <Ek index={quoteattr(str(index + 1))}>{escape(json.dumps(ek, ensure_ascii=False))}</Ek>\n"
            xml += "  </TaslakEkler>\n"

        xml += "</ebeyanname:Beyanname>"
        return xml


@dataclass
class BdpPackage:
    """Eğitim simülatörü yerel paket dosyası (.bxml / .zip)."""

    paket_adi: str
    dosya_yolu: str
    beyannameler: list[BdpDeclaration] = field(default_factory=list)
    olusturma_tarihi: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    gonderildi: bool = False
    gonderim_tarihi: str = ""


class BdpManager:
    """BDP beyannamelerini ve paketleme operasyonlarını yönetir."""

    def __init__(self, repo: Repository | None = None) -> None:
        self.repo = repo or Repository()
        self.edonusum_mgr = EDonusumManager(self.repo)

        # Yerel BDP depolama dizini (varsayılan ~/.zirvepardus/bdp/ veya /tmp/zirvepardus_bdp)
        custom_dir = os.environ.get("ZIRVE_BDP_DIR")
        if custom_dir:
            self.base_dir = Path(custom_dir)
        else:
            try:
                candidate = Path.home() / ".zirvepardus" / "bdp"
                candidate.mkdir(parents=True, exist_ok=True)
                self.base_dir = candidate
            except Exception:
                self.base_dir = Path("/tmp/zirvepardus_bdp")

        self.beyan_dir = self.base_dir / "beyannameler"
        self.paket_dir = self.base_dir / "paketler"

        self.beyan_dir.mkdir(parents=True, exist_ok=True)
        self.paket_dir.mkdir(parents=True, exist_ok=True)

        self._active_declaration: BdpDeclaration | None = None
        self._saved_declarations: list[BdpDeclaration] = []
        self._load_local_declarations()

    @property
    def active_declaration(self) -> BdpDeclaration | None:
        return self._active_declaration

    @active_declaration.setter
    def active_declaration(self, decl: BdpDeclaration | None) -> None:
        self._active_declaration = decl

    def create_new_declaration(
        self,
        firma_id: int,
        beyan_turu: str = "KDV1",
        donem_yil: int = 2026,
        donem_ay: int = 1,
        donem_ceyrek: int = 1,
    ) -> BdpDeclaration:
        """Yeni bir BDP beyannamesi oluşturur ve aktif mükellef verilerini bağlar."""
        meta = BEYANNAME_TURLERI.get(beyan_turu)
        if meta is None:
            raise ValueError(f"Desteklenmeyen beyanname türü: {beyan_turu}")
        firma = self.repo.get_firma(firma_id) or {}

        decl = BdpDeclaration(
            firma_id=firma_id,
            beyan_turu=beyan_turu,
            versiyon=meta["versiyon"],
            donem_yil=donem_yil,
            donem_ay=donem_ay,
            donem_ceyrek=donem_ceyrek,
            donem_tip=meta["donem_tip"],
            vergi_dairesi=firma.get("vergi_dairesi") or "Kızılbey Vergi Dairesi",
            vergi_no=firma.get("vergi_no") or "1234567890",
            tc_kimlik_no=firma.get("tc_kimlik_no") or "",
            unvan=firma.get("unvan") or "EĞİTİM TİCARET A.Ş.",
            ticaret_sicil_no=firma.get("ticaret_sicil_no") or "123456",
            eposta=firma.get("eposta") or "muhasebe@sirket.com.tr",
            telefon=firma.get("telefon") or "0312 123 45 67",
            duzenleyen_ad_soyad=firma.get("yetkili") or "SMMM MUSTAFA YILMAZ",
            duzenleyen_vkn="9876543210",
            duzenleyen_oda_sicil="06/12345",
        )

        # Varsayılan başlangıç değerleri
        if beyan_turu == "KDV1":
            decl.matrah_data = {"matrah_20": 100000.0, "matrah_10": 0.0, "matrah_1": 0.0}
            decl.indirim_data = {"onceki_devir": 5000.0, "bu_donem_indirilecek": 8000.0}
        elif beyan_turu == "MUHSGK":
            decl.matrah_data = {"calisan_sayisi": 3, "brut_ucret": 78016.50}
        elif beyan_turu in ("GECICI_GELIR", "GECICI_KURUM", "KURUMLAR"):
            decl.matrah_data = {"ticari_kar": 150000.0, "kkeg": 12500.0}
            decl.indirim_data = {"gecmis_yil_zarari": 0.0, "mahsup_edilecek_tevkifat": 5000.0}

        decl.calculate_results()
        self._active_declaration = decl
        return decl

    def import_from_zirve(
        self,
        firma_id: int,
        beyan_turu: str,
        donem_yil: int,
        donem_ay: int,
        donem_ceyrek: int = 1,
    ) -> BdpDeclaration:
        """Zirve Pardus ön ve genel muhasebe kayıtlarından beyannameyi birebir doldurur."""
        decl = self.create_new_declaration(firma_id, beyan_turu, donem_yil, donem_ay, donem_ceyrek)
        bz = self.repo.get_beyanname_ozetleri(firma_id, donem_ay=donem_ay, donem_yil=donem_yil)

        if beyan_turu == "KDV1":
            oran_dagilimi = bz.get("oran_dagilimi", {})
            m20 = float(oran_dagilimi.get(20.0, {}).get("matrah", 0.0))
            m10 = float(oran_dagilimi.get(10.0, {}).get("matrah", 0.0))
            m1 = float(oran_dagilimi.get(1.0, {}).get("matrah", 0.0))

            if m20 == 0.0 and m10 == 0.0 and m1 == 0.0:
                m20 = float(bz.get("matrah_toplam", 75000.0))

            decl.matrah_data = {"matrah_20": m20, "matrah_10": m10, "matrah_1": m1}
            decl.indirim_data = {
                "onceki_devir": float(bz.get("onceki_devreden_kdv", 0.0)),
                "bu_donem_indirilecek": float(bz.get("indirilecek_kdv", 0.0)),
            }
        elif beyan_turu == "MUHSGK":
            decl.matrah_data = {
                "calisan_sayisi": int(bz.get("bordro_sayisi", 1)),
                "brut_ucret": float(bz.get("toplam_brut_ucret", 26005.50)),
                "gelir_vergisi_stopaji": float(bz.get("muhtasar_gv", 3900.0)),
                "damga_vergisi_stopaji": float(bz.get("muhtasar_dv", 197.38)),
            }

        decl.calculate_results()
        self._active_declaration = decl
        return decl

    def save_declaration(self, decl: BdpDeclaration) -> str:
        """Beyannameyi yerel diske BDP formatında kaydeder."""
        decl.calculate_results()
        fname = f"{decl.beyan_turu}_{decl.donem_yil}_{decl.donem_ay:02d}_{decl.vergi_no or decl.tc_kimlik_no}.bdp"
        decl.dosya_adi = fname
        decl.durum = "KAYDEDILDI"

        fpath = self.beyan_dir / fname
        data = asdict(decl)
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        # Listeyi güncelle
        existing = next((i for i, d in enumerate(self._saved_declarations) if d.dosya_adi == fname), None)
        if existing is not None:
            self._saved_declarations[existing] = decl
        else:
            self._saved_declarations.append(decl)

        return str(fpath)

    def export_draft_json(self, decl: BdpDeclaration, file_path: str | Path) -> Path:
        """Taslağın JSON yedeğini seçilen dosyaya dışa aktarır."""
        decl.calculate_results()
        path = Path(file_path)
        path.write_text(
            json.dumps(asdict(decl), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return path

    @staticmethod
    def export_draft_xml(decl: BdpDeclaration, file_path: str | Path) -> Path:
        """Resmî GİB formatı olmayan taslak XML'i seçilen dosyaya yazar."""
        path = Path(file_path)
        path.write_text(decl.to_xml(), encoding="utf-8")
        return path

    def list_saved_declarations(self) -> list[BdpDeclaration]:
        """Kayıtlı ve paketlenmeye hazır beyannameleri listeler."""
        self._load_local_declarations()
        return list(self._saved_declarations)

    def load_declaration(self, file_path: str | Path) -> BdpDeclaration:
        """Yerel taslak JSON dosyasını doğrulayıp beyanname modeline yükler."""
        path = Path(file_path)
        try:
            with path.open(encoding="utf-8") as file:
                data = json.load(file)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"Taslak dosyası okunamadı: {path}: {exc}") from exc

        decl = self._declaration_from_data(data, path)
        self._active_declaration = decl
        return decl

    @staticmethod
    def _declaration_from_data(data: Any, source: Path) -> BdpDeclaration:
        if not isinstance(data, dict):
            raise ValueError(f"Taslak dosyasının kökü JSON nesnesi olmalıdır: {source}")

        allowed_fields = {item.name for item in fields(BdpDeclaration)}
        unknown_fields = data.keys() - allowed_fields
        if unknown_fields:
            unknown = ", ".join(sorted(unknown_fields))
            raise ValueError(f"Taslak dosyasında tanınmayan alan(lar) var ({unknown}): {source}")

        if not isinstance(data.get("beyan_turu"), str) or not data["beyan_turu"].strip():
            raise ValueError(f"Taslakta geçerli 'beyan_turu' alanı bulunmalıdır: {source}")
        for field_name in ("donem_yil", "donem_ay", "donem_ceyrek"):
            value = data.get(field_name)
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"Taslak alanı '{field_name}' tam sayı olmalıdır: {source}")
        for field_name in ("matrah_data", "indirim_data", "sonuc_data"):
            if field_name in data and not isinstance(data[field_name], dict):
                raise ValueError(f"Taslak alanı '{field_name}' JSON nesnesi olmalıdır: {source}")
        if "ekler_data" in data and (
            not isinstance(data["ekler_data"], list)
            or any(not isinstance(item, dict) for item in data["ekler_data"])
        ):
            raise ValueError(f"Taslak alanı 'ekler_data' nesne listesi olmalıdır: {source}")

        try:
            decl = BdpDeclaration(**data)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Taslak dosyasındaki alanlar yüklenemedi: {source}: {exc}") from exc
        if not decl.dosya_adi:
            decl.dosya_adi = source.name
        return decl

    def _load_local_declarations(self) -> None:
        self._saved_declarations = []
        if not self.beyan_dir.exists():
            return
        for f in self.beyan_dir.glob("*.bdp"):
            try:
                with f.open(encoding="utf-8") as file:
                    data = json.load(file)
                self._saved_declarations.append(self._declaration_from_data(data, f))
            except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                logger.warning("Yerel beyanname taslağı yüklenemedi (%s): %s", f, exc)

    def create_package(self, decl_list: list[BdpDeclaration], paket_adi: str) -> BdpPackage:
        """Seçili beyannameleri BDP paketine (.bxml) dönüştürür."""
        if not paket_adi.endswith(".bxml") and not paket_adi.endswith(".zip"):
            paket_adi += ".bxml"

        fpath = self.paket_dir / paket_adi
        pkg_data = {
            "paket_adi": paket_adi,
            "olusturma_tarihi": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "beyanname_sayisi": len(decl_list),
            "beyannameler": [d.to_xml() for d in decl_list],
        }

        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(pkg_data, f, ensure_ascii=False, indent=2)

        for d in decl_list:
            d.durum = "PAKETLENDI"
            self.save_declaration(d)

        pkg = BdpPackage(
            paket_adi=paket_adi,
            dosya_yolu=str(fpath),
            beyannameler=decl_list,
        )
        return pkg

    def send_package_to_ebeyanname(self, pkg: BdpPackage, firma_id: int) -> int:
        """Paketi uygulamanın yerel e-Beyanname eğitim simülasyonuna kaydeder."""
        if not pkg.beyannameler:
            raise ValueError("Paket içerisinde gönderilecek beyanname bulunamadı.")

        ilk_beyan = pkg.beyannameler[0]
        ilk_beyan.calculate_results()

        odenecek = float(ilk_beyan.sonuc_data.get("odenecek_vergi", 0.0))
        damga = float(ilk_beyan.sonuc_data.get("damga_vergisi", 584.20))

        # Şematron doğrulama kontrolü
        hatalar = ilk_beyan.validate_local()
        sematron_hatali = len(hatalar) > 0
        hata_mesaji = "\n".join(hatalar) if sematron_hatali else ""

        p_id = self.edonusum_mgr.yukle_ebeyanname_paket(
            firma_id=firma_id,
            paket_adi=pkg.paket_adi,
            donem_ay=ilk_beyan.donem_ay,
            donem_yil=ilk_beyan.donem_yil,
            beyan_turu=ilk_beyan.beyan_turu,
            odenecek_vergi=odenecek,
            damga_vergisi=damga,
            sematron_hatasi_var_mi=sematron_hatali,
            hata_mesaji=hata_mesaji,
            xml_icerik=ilk_beyan.to_xml(),
        )

        pkg.gonderildi = True
        pkg.gonderim_tarihi = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        for d in pkg.beyannameler:
            d.durum = "GONDERILDI"
            self.save_declaration(d)

        return p_id
