"""e-Dönüşüm simülatörü için resmi platform arayüz stilleri ve resmi belge HTML şablonları.

GİB e-Beyanname, Dijital Vergi Dairesi, SGK İşveren Sistemi, Defter-Beyan Sistemi,
e-Defter ve e-Arşiv Fatura şablonlarını gerçeğe birebir uygun şekilde üretir.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from zirvepardus.db.repository import fmt_money

# ----------------------------------------------------------------------
# RENK VE TEMA SABİTLERİ (Resmi Kamu Portalları Görsel Kimliği)
# ----------------------------------------------------------------------
PORTAL_COLORS = {
    # GİB e-Beyanname (Klasik e-Beyanname Lacivert / Sarı-Altın)
    "ebyn_bg": "#0B2545",
    "ebyn_banner": "#003366",
    "ebyn_gold": "#DAA520",
    "ebyn_border": "#B0C4DE",
    # GİB Dijital Vergi Dairesi (Modern Kırmızı / Antrasit)
    "dvd_primary": "#B71C1C",
    "dvd_dark": "#1E293B",
    "dvd_bg": "#F8FAFC",
    "dvd_card": "#FFFFFF",
    # SGK e-Sigorta İşveren Sistemi (SGK Mavisi / Kırmızı)
    "sgk_blue": "#005696",
    "sgk_banner": "#01447B",
    "sgk_red": "#C62828",
    "sgk_light": "#EDF5FA",
    # Defter-Beyan Sistemi (DBS Koyu Mavi / Turuncu)
    "dbs_header": "#1B3A57",
    "dbs_orange": "#E65100",
    "dbs_sidebar": "#2C4A6F",
    "dbs_active": "#FFA726",
    # e-Defter Portalı (Zümrüt Yeşili / Lacivert)
    "edefter_dark": "#004D40",
    "edefter_accent": "#00897B",
    "edefter_gold": "#FFA000",
    # e-Arşiv Fatura (Kurumsal Gri / Turuncu)
    "earsiv_slate": "#37474F",
    "earsiv_accent": "#FF6F00",
}


# ----------------------------------------------------------------------
# RESMİ BELGE HTML ŞABLONLARI (Barkodlu, Karekodlu ve Mühürlü Çıktılar)
# ----------------------------------------------------------------------

def generate_gib_tahakkuk_html(firma: dict[str, Any], paket: dict[str, Any]) -> str:
    """GİB standartlarında resmi Beyanname Tahakkuk Fişi üretir."""
    unvan = firma.get("unvan", "Mükellef")
    vkn = firma.get("vergi_no") or firma.get("tc_kimlik_no") or "1234567890"
    vd = firma.get("vergi_dairesi") or "Karaköy Vergi Dairesi"
    beyan_turu = paket.get("beyan_turu", "KDV1")
    donem = f"{paket.get('donem_yil')}/{paket.get('donem_ay'):02d}"
    tahakkuk_no = paket.get("tahakkuk_no") or "THK-2026-000123"
    barkod = paket.get("barkod") or "BEY-98765432"
    vade = paket.get("vade_tarihi") or f"{paket.get('donem_yil')}-{paket.get('donem_ay'):02d}-26"
    vergi_tutari = float(paket.get("odenecek_vergi", 0.0))
    damga = float(paket.get("damga_vergisi", 584.20))
    toplam = vergi_tutari + damga

    DECLARATION_TAX_MAP = {
        "KDV1": ("0015", "KATMA DEĞER VERGİSİ (KDV-1)"),
        "KDV2": ("0015.02", "KATMA DEĞER VERGİSİ (TEVKİFAT - KDV-2)"),
        "KDV4": ("0015.04", "HASILAT ESASLI KAZANÇ KDV BEYANNAMESİ (KDV-4)"),
        "MUHSGK": ("0003", "MUHTASAR VE PRİM HİZMET BEYANNAMESİ"),
        "GECICI_GELIR": ("0032", "GELİR GEÇİCİ VERGİSİ"),
        "GECICI_KURUM": ("0033", "KURUMLAR GEÇİCİ VERGİSİ"),
        "GECICI": ("0033", "KURUMLAR GEÇİCİ VERGİSİ"),
        "YILLIK_GELIR": ("0001", "YILLIK GELİR VERGİSİ"),
        "YILLIK_KURUMLAR": ("0010", "YILLIK KURUMLAR VERGİSİ"),
        "BABS": ("FORM_BABS", "FORM Ba VE FORM Bs BİLDİRİMİ"),
        "DAMGA": ("0040", "DAMGA VERGİSİ (SÖZLEŞMELER)"),
        "OTV1": ("0071", "ÖZEL TÜKETİM VERGİSİ (I SAYILI LİSTE - PETROL & GAZ)"),
        "OTV2": ("0073", "ÖZEL TÜKETİM VERGİSİ (II SAYILI LİSTE - MOTORLU TAŞITLAR)"),
        "OTV3": ("0074", "ÖZEL TÜKETİM VERGİSİ (III SAYILI LİSTE - TÜTÜN & ALKOL)"),
        "OTV4": ("0075", "ÖZEL TÜKETİM VERGİSİ (IV SAYILI LİSTE - DAYANIKLI TÜKETİM)"),
        "KONAKLAMA": ("0053", "KONAKLAMA VERGİSİ BEYANNAMESİ (%2)"),
        "TURIZM": ("0059", "TURİZM PAYI BEYANNAMESİ"),
        "GEKAP": ("0057", "GERİ KAZANIM KATILIM PAYI BEYANNAMESİ (GEKAP)"),
    }

    match_tuple = DECLARATION_TAX_MAP.get(beyan_turu)
    if not match_tuple:
        for k, v in DECLARATION_TAX_MAP.items():
            if k in beyan_turu:
                match_tuple = v
                break
    if not match_tuple:
        match_tuple = ("0015", f"{beyan_turu} BEYANNAMESİ")

    vergi_kodu, vergi_adi = match_tuple

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
      body {{ font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif; font-size: 11px; margin: 15px; color: #111; }}
      .header {{ text-align: center; border-bottom: 2px solid #003366; padding-bottom: 8px; margin-bottom: 12px; }}
      .header h2 {{ margin: 0; font-size: 15px; color: #003366; }}
      .header h3 {{ margin: 3px 0 0; font-size: 13px; color: #C62828; }}
      .header h4 {{ margin: 3px 0 0; font-size: 12px; }}
      .meta-box {{ width: 100%; border-collapse: collapse; margin-bottom: 12px; }}
      .meta-box td {{ padding: 4px 6px; border: 1px solid #999; }}
      .meta-box .lbl {{ background: #f0f4f8; font-weight: bold; width: 22%; }}
      .tbl-hesap {{ width: 100%; border-collapse: collapse; margin-bottom: 15px; }}
      .tbl-hesap th {{ background: #003366; color: white; padding: 6px; border: 1px solid #002244; font-size: 11px; }}
      .tbl-hesap td {{ padding: 6px; border: 1px solid #ccc; font-size: 11px; }}
      .tbl-hesap .tot {{ font-weight: bold; background: #fff9c4; font-size: 12px; }}
      .footer-seal {{ margin-top: 15px; border-top: 1px dashed #666; padding-top: 10px; display: flex; justify-content: space-between; }}
      .barcode-box {{ border: 2px dashed #003366; padding: 8px; text-align: center; font-family: monospace; font-size: 14px; font-weight: bold; background: #fafafa; }}
      .stamp-box {{ border: 2px solid #C62828; padding: 8px; text-align: center; color: #C62828; font-weight: bold; border-radius: 4px; }}
      .notice {{ font-size: 9px; color: #555; margin-top: 15px; line-height: 1.3; }}
    </style>
    </head>
    <body>

    <div class="header">
      <h2>T.C. HAZİNE VE MALİYE BAKANLIĞI</h2>
      <h3>GELİR İDARESİ BAŞKANLIĞI</h3>
      <h4>BEYANNAME TAHAKKUK FİŞİ</h4>
    </div>

    <table class="meta-box">
      <tr>
        <td class="lbl">Tahakkuk Fiş No:</td>
        <td><b>{tahakkuk_no}</b></td>
        <td class="lbl">Vergi Dairesi:</td>
        <td><b>{vd}</b></td>
      </tr>
      <tr>
        <td class="lbl">Mükellef Unvanı:</td>
        <td><b>{unvan}</b></td>
        <td class="lbl">Vergi / TC Kimlik No:</td>
        <td><b>{vkn}</b></td>
      </tr>
      <tr>
        <td class="lbl">Vergilendirme Dönemi:</td>
        <td><b>{donem}</b></td>
        <td class="lbl">Ödeme Vadesi:</td>
        <td style="color:#C62828; font-weight:bold;">{vade}</td>
      </tr>
      <tr>
        <td class="lbl">Beyanname Türü:</td>
        <td>{beyan_turu} ({paket.get('onay_turu', 'NORMAL')} BEYANNAME)</td>
        <td class="lbl">Onay Tarih / Saat:</td>
        <td>{datetime.now().strftime('%d.%m.%Y %H:%M:%S')}</td>
      </tr>
    </table>

    <table class="tbl-hesap">
      <thead>
        <tr>
          <th style="width: 12%;">Vergi Kodu</th>
          <th>Vergi / Harç Açıklaması</th>
          <th style="width: 25%; text-align: right;">Hesaplanan Tutar (TL)</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td align="center"><b>{vergi_kodu}</b></td>
          <td>{vergi_adi}</td>
          <td align="right"><b>{fmt_money(vergi_tutari)} TL</b></td>
        </tr>
        <tr>
          <td align="center"><b>1047</b></td>
          <td>DAMGA VERGİSİ (BEYANNAMELER)</td>
          <td align="right"><b>{fmt_money(damga)} TL</b></td>
        </tr>
        <tr class="tot">
          <td colspan="2" align="right">GENEL TOPLAM TAHAKKUK EDEN:</td>
          <td align="right" style="color:#003366;"><b>{fmt_money(toplam)} TL</b></td>
        </tr>
      </tbody>
    </table>

    <table style="width: 100%;">
      <tr>
        <td style="width: 50%; vertical-align: top;">
          <div class="barcode-box">
            ||||| | |||| ||| |||||| ||||| ||||<br>
            {barkod}<br>
            <span style="font-size: 10px; font-weight: normal; color: #555;">GİB e-Beyanname Doğrulama Kodu</span>
          </div>
        </td>
        <td style="width: 10%;"></td>
        <td style="width: 40%; vertical-align: top;">
          <div class="stamp-box">
            GELİR İDARESİ BAŞKANLIĞI<br>
            ELEKTRONİK ORTAMDA ONAYLANMIŞTIR<br>
            5070 SAYILI ELEKTRONİK İMZA KANUNU
          </div>
        </td>
      </tr>
    </table>

    <div class="notice">
      <b>Önemli Hatırlatma:</b> Bu tahakkuk fişi 213 sayılı Vergi Usul Kanunu uyarınca elektronik ortamda düzenlenmiştir.
      Ödemelerinizi Gelir İdaresi Başkanlığı Dijital Vergi Dairesi üzerinden sanal POS ile veya anlaşmalı bankalar aracılığıyla
      vadesi ({vade}) gün sonuna kadar yapabilirsiniz.
    </div>

    </body>
    </html>
    """


def generate_gib_beyanname_html(firma: dict[str, Any], paket: dict[str, Any]) -> str:
    """GİB standartlarında resmi onaylı Beyanname belgesi üretir."""
    unvan = firma.get("unvan", "Mükellef")
    vkn = firma.get("vergi_no") or firma.get("tc_kimlik_no") or "1234567890"
    vd = firma.get("vergi_dairesi") or "Karaköy Vergi Dairesi"
    beyan_turu = paket.get("beyan_turu", "KDV1")
    donem = f"{paket.get('donem_yil')}/{paket.get('donem_ay'):02d}"
    tahakkuk_no = paket.get("tahakkuk_no") or "THK-2026-000123"
    barkod = paket.get("barkod") or "BEY-98765432"
    vergi_tutari = float(paket.get("odenecek_vergi", 0.0))
    damga = float(paket.get("damga_vergisi", 584.20))
    onay_tarihi = paket.get("onay_zamani") or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    DECLARATION_TAX_MAP = {
        "KDV1": ("0015", "KATMA DEĞER VERGİSİ (KDV-1)"),
        "KDV2": ("0015.02", "KATMA DEĞER VERGİSİ (TEVKİFAT - KDV-2)"),
        "KDV4": ("0015.04", "HASILAT ESASLI KAZANÇ KDV BEYANNAMESİ (KDV-4)"),
        "MUHSGK": ("0003", "MUHTASAR VE PRİM HİZMET BEYANNAMESİ"),
        "GECICI_GELIR": ("0032", "GELİR GEÇİCİ VERGİSİ"),
        "GECICI_KURUM": ("0033", "KURUMLAR GEÇİCİ VERGİSİ"),
        "GECICI": ("0033", "KURUMLAR GEÇİCİ VERGİSİ"),
        "YILLIK_GELIR": ("0001", "YILLIK GELİR VERGİSİ"),
        "YILLIK_KURUMLAR": ("0010", "YILLIK KURUMLAR VERGİSİ"),
        "BABS": ("FORM_BABS", "FORM Ba VE FORM Bs BİLDİRİMİ"),
        "DAMGA": ("0040", "DAMGA VERGİSİ (SÖZLEŞMELER)"),
        "OTV1": ("0071", "ÖZEL TÜKETİM VERGİSİ (I SAYILI LİSTE - PETROL & GAZ)"),
        "OTV2": ("0073", "ÖZEL TÜKETİM VERGİSİ (II SAYILI LİSTE - MOTORLU TAŞITLAR)"),
        "OTV3": ("0074", "ÖZEL TÜKETİM VERGİSİ (III SAYILI LİSTE - TÜTÜN & ALKOL)"),
        "OTV4": ("0075", "ÖZEL TÜKETİM VERGİSİ (IV SAYILI LİSTE - DAYANIKLI TÜKETİM)"),
        "KONAKLAMA": ("0053", "KONAKLAMA VERGİSİ BEYANNAMESİ (%2)"),
        "TURIZM": ("0059", "TURİZM PAYI BEYANNAMESİ"),
        "GEKAP": ("0057", "GERİ KAZANIM KATILIM PAYI BEYANNAMESİ (GEKAP)"),
    }

    match_tuple = DECLARATION_TAX_MAP.get(beyan_turu)
    if not match_tuple:
        for k, v in DECLARATION_TAX_MAP.items():
            if k in beyan_turu:
                match_tuple = v
                break
    if not match_tuple:
        match_tuple = ("0015", f"{beyan_turu} BEYANNAMESİ")

    vergi_kodu, vergi_adi = match_tuple

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
      body {{ font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif; font-size: 11px; margin: 20px; color: #111; }}
      .header {{ text-align: center; border-bottom: 2px solid #8B0000; padding-bottom: 8px; margin-bottom: 12px; }}
      .header h2 {{ margin: 0; font-size: 14px; color: #8B0000; }}
      .header h3 {{ margin: 4px 0 0; font-size: 13px; color: #111; }}
      .box {{ width: 100%; border-collapse: collapse; margin-bottom: 10px; }}
      .box td, .box th {{ padding: 5px 8px; border: 1px solid #888; }}
      .box th {{ background: #F8FAFC; text-align: left; }}
      .lbl {{ background: #FEF3C7; font-weight: bold; width: 28%; }}
      .tbl {{ width: 100%; border-collapse: collapse; margin-top: 10px; }}
      .tbl th, .tbl td {{ border: 1px solid #999; padding: 6px; }}
      .tbl th {{ background: #8B0000; color: white; }}
      .num {{ text-align: right; }}
      .total-row {{ font-weight: bold; background: #FFFBEB; }}
      .footer-box {{ width: 100%; margin-top: 25px; }}
      .stamp-box {{ border: 2px solid #8B0000; padding: 8px; text-align: center; color: #8B0000; font-weight: bold; font-size: 10px; }}
      .barcode-box {{ font-family: monospace; font-size: 14px; font-weight: bold; text-align: center; letter-spacing: 3px; border: 1px solid #333; padding: 6px; background: #F8FAFC; }}
    </style>
    </head>
    <body>

    <div class="header">
      <h2>T.C. HAZİNE VE MALİYE BAKANLIĞI — GELİR İDARESİ BAŞKANLIĞI</h2>
      <h3>ELEKTRONİK ORTAMDA ONAYLANAN RESMİ BEYANNAME</h3>
      <div style="font-size: 11px; color: #555; margin-top: 4px;">e-Beyanname Portalı (ebyn.gib.gov.tr) Sistem Çıktısı</div>
    </div>

    <table class="box">
      <tr>
        <td class="lbl">Vergi Dairesi:</td>
        <td><b>{vd}</b></td>
        <td class="lbl">Vergilendirme Dönemi:</td>
        <td><b>{donem}</b></td>
      </tr>
      <tr>
        <td class="lbl">Mükellef Adı / Unvanı:</td>
        <td><b>{unvan}</b></td>
        <td class="lbl">VKN / TCKN:</td>
        <td><b>{vkn}</b></td>
      </tr>
      <tr>
        <td class="lbl">Beyanname Türü:</td>
        <td><b>{vergi_adi} ({vergi_kodu})</b></td>
        <td class="lbl">Onay / Tahakkuk No:</td>
        <td><b style="color:#8B0000;">{tahakkuk_no}</b></td>
      </tr>
      <tr>
        <td class="lbl">e-İmza Onay Zamanı:</td>
        <td>{onay_tarihi}</td>
        <td class="lbl">Güvenlik Barkodu:</td>
        <td>{barkod}</td>
      </tr>
    </table>

    <table class="tbl">
      <thead>
        <tr>
          <th>Vergi Kodu</th>
          <th>Vergi Türü ve Beyan Detayı</th>
          <th style="width: 140px; text-align: right;">Matrah (TL)</th>
          <th style="width: 140px; text-align: right;">Hesaplanan Tutar (TL)</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>{vergi_kodu}</td>
          <td>{vergi_adi}</td>
          <td class="num">{fmt_money(vergi_tutari * 5.0)} TL</td>
          <td class="num">{fmt_money(vergi_tutari)} TL</td>
        </tr>
        <tr>
          <td>0040</td>
          <td>Damga Vergisi (Beyanname Damga Pulu)</td>
          <td class="num">Resmi Tarife</td>
          <td class="num">{fmt_money(damga)} TL</td>
        </tr>
        <tr class="total-row">
          <td colspan="3" style="text-align: right;">TOPLAM ÖDENECEK TAHAKKUK:</td>
          <td class="num" style="color: #8B0000;">{fmt_money(vergi_tutari + damga)} TL</td>
        </tr>
      </tbody>
    </table>

    <table class="footer-box">
      <tr>
        <td style="width: 45%; vertical-align: top;">
          <div class="barcode-box">
            ||||| | |||| ||| ||||||| ||||<br>
            *{barkod}*
          </div>
        </td>
        <td style="width: 10%;"></td>
        <td style="width: 45%; vertical-align: top;">
          <div class="stamp-box">
            T.C. GELİR İDARESİ BAŞKANLIĞI<br>
            ELEKTRONİK ORTAMDA ONAYLANMIŞTIR<br>
            5070 Sayılı Kanun Uyarınca Geçerli Resmi Belgedir
          </div>
        </td>
      </tr>
    </table>

    </body>
    </html>
    """


def generate_sgk_ise_giris_html(firma: dict[str, Any], kayit: dict[str, Any]) -> str:
    """SGK resmi formatında barkodlu Sigortalı İşe Giriş Bildirgesi üretir."""
    unvan = firma.get("unvan", "İşveren")
    sgk_sicil = firma.get("sgk_sicil_no") or "2.1234.01.01.1234567.034.01-44"
    tc = kayit.get("tc_kimlik_no", "10000000000")
    ad_soyad = kayit.get("ad_soyad", "Ad Soyad")
    tarih = kayit.get("islem_tarihi", date.today().strftime("%Y-%m-%d"))
    sigorta_kolu = kayit.get("sigorta_kolu", "01-Tüm Sigorta Kolları")
    meslek_kodu = kayit.get("meslek_kodu", "4311.01")
    meslek_adi = kayit.get("meslek_adi", "Muhasebeci")
    ucret = float(kayit.get("ucret", 26005.50))
    barkod = kayit.get("barkod") or "SGK-1234567890"
    ref_no = kayit.get("referans_no") or "REF-2026-987"

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
      body {{ font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif; font-size: 11px; margin: 15px; color: #111; }}
      .header {{ text-align: center; border-bottom: 2px solid #005696; padding-bottom: 6px; margin-bottom: 12px; }}
      .header h2 {{ margin: 0; font-size: 14px; color: #005696; }}
      .header h3 {{ margin: 3px 0 0; font-size: 13px; color: #C62828; }}
      .box {{ width: 100%; border-collapse: collapse; margin-bottom: 10px; }}
      .box td {{ padding: 5px; border: 1px solid #999; }}
      .box .lbl {{ background: #edf5fa; font-weight: bold; width: 26%; }}
      .section-title {{ background: #005696; color: white; padding: 4px 8px; font-weight: bold; font-size: 11px; margin-top: 10px; margin-bottom: 4px; }}
      .footer-tbl {{ width: 100%; margin-top: 15px; }}
      .barcode-box {{ border: 2px solid #005696; padding: 8px; text-align: center; font-family: monospace; font-size: 13px; font-weight: bold; background: #fafafa; }}
      .sgk-seal {{ border: 2px solid #005696; padding: 8px; text-align: center; color: #005696; font-weight: bold; }}
      .warn {{ font-size: 9px; color: #555; margin-top: 10px; }}
    </style>
    </head>
    <body>

    <div class="header">
      <h2>T.C. SOSYAL GÜVENLİK KURUMU BAŞKANLIĞI</h2>
      <h3>SİGORTALI İŞE GİRİŞ BİLDİRGESİ (4/1-a)</h3>
      <div style="font-size: 10px; color: #444; margin-top: 3px;">5510 Sayılı Kanunun 8 inci Maddesi Uyarınca Düzenlenmiştir</div>
    </div>

    <div class="section-title">A- SİGORTALININ KİMLİK VE İLETİŞİM BİLGİLERİ</div>
    <table class="box">
      <tr>
        <td class="lbl">T.C. Kimlik No:</td>
        <td><b>{tc}</b></td>
        <td class="lbl">Adı Soyadı:</td>
        <td><b>{ad_soyad}</b></td>
      </tr>
      <tr>
        <td class="lbl">Sigortalılık Türü:</td>
        <td>4/1-a (Hizmet Akdiyle Çalışanlar)</td>
        <td class="lbl">Uyruğu:</td>
        <td>T.C.</td>
      </tr>
    </table>

    <div class="section-title">B- İŞYERİ VE ÇALIŞMA BİLGİLERİ</div>
    <table class="box">
      <tr>
        <td class="lbl">İşveren Unvanı:</td>
        <td colspan="3"><b>{unvan}</b></td>
      </tr>
      <tr>
        <td class="lbl">İşyeri SGK Sicil No:</td>
        <td colspan="3"><b>{sgk_sicil}</b></td>
      </tr>
      <tr>
        <td class="lbl">İşe Başlama Tarihi:</td>
        <td style="color:#C62828; font-weight:bold;">{tarih}</td>
        <td class="lbl">Sigorta Kolu Kodu:</td>
        <td><b>{sigorta_kolu}</b></td>
      </tr>
      <tr>
        <td class="lbl">Meslek Kodu ve Adı:</td>
        <td colspan="3"><b>{meslek_kodu}</b> — {meslek_adi}</td>
      </tr>
      <tr>
        <td class="lbl">İlk Girişteki Brüt Ücret:</td>
        <td><b>{fmt_money(ucret)} TL</b></td>
        <td class="lbl">Çalışma Şekli:</td>
        <td>Tam Zamanlı (Daimi)</td>
      </tr>
    </table>

    <table class="footer-tbl">
      <tr>
        <td style="width: 55%; vertical-align: top;">
          <div class="barcode-box">
            ||||| ||| ||||||| |||| |||||| ||||||||<br>
            {barkod}<br>
            <span style="font-size: 9px; font-weight: normal; color: #555;">Kayıt Referans No: {ref_no}</span>
          </div>
        </td>
        <td style="width: 5%;"></td>
        <td style="width: 40%; vertical-align: top;">
          <div class="sgk-seal">
            SOSYAL GÜVENLİK KURUMU<br>
            e-SİGORTA KANALIYLA<br>
            ONAYLANMIŞTIR
          </div>
        </td>
      </tr>
    </table>

    <div class="warn">
      <b>Yasal Uyarı:</b> 5510 sayılı Kanun uyarınca sigortalı işe giriş bildirgesi çalışmaya başlanılan tarihten en geç 1 gün önce
      Kuruma elektronik ortamda verilmek zorundadır. Yasal süresinden sonra verilen bildirgeler için bir asgari ücret tutarında
      idari para cezası uygulanır.
    </div>

    </body>
    </html>
    """


def generate_sgk_isten_ayrilis_html(firma: dict[str, Any], kayit: dict[str, Any]) -> str:
    """SGK resmi formatında Sigortalı İşten Ayrılış Bildirgesi üretir."""
    unvan = firma.get("unvan", "İşveren")
    sgk_sicil = firma.get("sgk_sicil_no") or "2.1234.01.01.1234567.034.01-44"
    tc = kayit.get("tc_kimlik_no", "10000000000")
    ad_soyad = kayit.get("ad_soyad", "Ad Soyad")
    tarih = kayit.get("islem_tarihi", date.today().strftime("%Y-%m-%d"))
    cikis_kodu = kayit.get("cikis_nedeni_kodu") or "04"
    cikis_ad = kayit.get("cikis_nedeni_aciklama") or "Belirsiz süreli iş sözleşmesinin işveren tarafından haklı sebep bildirilmeden feshi"
    barkod = kayit.get("barkod") or "SGK-AYR-998877"

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
      body {{ font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif; font-size: 11px; margin: 15px; color: #111; }}
      .header {{ text-align: center; border-bottom: 2px solid #C62828; padding-bottom: 6px; margin-bottom: 12px; }}
      .header h2 {{ margin: 0; font-size: 14px; color: #005696; }}
      .header h3 {{ margin: 3px 0 0; font-size: 13px; color: #C62828; }}
      .box {{ width: 100%; border-collapse: collapse; margin-bottom: 10px; }}
      .box td {{ padding: 5px; border: 1px solid #999; }}
      .box .lbl {{ background: #ffeeee; font-weight: bold; width: 28%; }}
      .section-title {{ background: #C62828; color: white; padding: 4px 8px; font-weight: bold; font-size: 11px; margin-top: 10px; margin-bottom: 4px; }}
      .barcode-box {{ border: 2px solid #C62828; padding: 8px; text-align: center; font-family: monospace; font-size: 13px; font-weight: bold; background: #fafafa; }}
    </style>
    </head>
    <body>

    <div class="header">
      <h2>T.C. SOSYAL GÜVENLİK KURUMU BAŞKANLIĞI</h2>
      <h3>SİGORTALI İŞTEN AYRILIŞ BİLDİRGESİ (4/1-a)</h3>
      <div style="font-size: 10px; color: #444; margin-top: 3px;">5510 Sayılı Kanunun 9 uncu Maddesi Uyarınca Düzenlenmiştir</div>
    </div>

    <div class="section-title">A- SİGORTALI VE İŞYERİ BİLGİLERİ</div>
    <table class="box">
      <tr>
        <td class="lbl">T.C. Kimlik No:</td>
        <td><b>{tc}</b></td>
        <td class="lbl">Adı Soyadı:</td>
        <td><b>{ad_soyad}</b></td>
      </tr>
      <tr>
        <td class="lbl">İşyeri Sicil No:</td>
        <td><b>{sgk_sicil}</b></td>
        <td class="lbl">İşveren Unvanı:</td>
        <td><b>{unvan}</b></td>
      </tr>
      <tr>
        <td class="lbl">İşten Ayrılış Tarihi:</td>
        <td style="color:#C62828; font-weight:bold;">{tarih}</td>
        <td class="lbl">Ayrılış Nedeni Kodu:</td>
        <td><b>{cikis_kodu}</b> — {cikis_ad}</td>
      </tr>
      <tr>
        <td class="lbl">Kıdem Tazminatına Hak Kazandı mı?</td>
        <td>{"EVET" if cikis_kodu in ("04", "05", "14") else "HAYIR"}</td>
        <td class="lbl">İhbar Tazminatına Hak Kazandı mı?</td>
        <td>{"EVET" if cikis_kodu == "04" else "HAYIR"}</td>
      </tr>
    </table>

    <div class="section-title">B- SİGORTALININ SON 5 AYA AİT AYLIK PRİME ESAS BRÜT KAZANÇ BİLGİLERİ</div>
    <table class="box">
      <tr style="background: #f5f5f5; font-weight: bold; text-align: center;">
        <td style="width: 15%;">Dönem (Ay/Yıl)</td>
        <td style="width: 15%;">Prim Ödeme Gün</td>
        <td style="width: 25%;">Hak Edilen Ücret</td>
        <td style="width: 20%;">Prim / İkramiye</td>
        <td style="width: 25%;">Prime Esas Kazanç (PEK)</td>
      </tr>
      {kayit.get("son_kazanclar_html") or f'''
      <tr>
        <td style="text-align: center;">{tarih[:7]}</td>
        <td style="text-align: center;">30</td>
        <td style="text-align: right;">{kayit.get("ucret", 26005.50):,.2f} TL</td>
        <td style="text-align: right;">0,00 TL</td>
        <td style="text-align: right; font-weight: bold;">{kayit.get("ucret", 26005.50):,.2f} TL</td>
      </tr>
      '''}
    </table>

    <table style="width: 100%; margin-top: 15px;">
      <tr>
        <td style="width: 60%;">
          <div class="barcode-box">
            ||||| |||||| |||| ||||||| |||| ||||<br>
            {barkod}<br>
            <span style="font-size: 9px; font-weight: normal; color: #555;">SGK e-Sigorta Ayrılış Belge No</span>
          </div>
        </td>
        <td style="width: 40%; text-align: center;">
          <div style="border: 2px solid #005696; padding: 10px; font-weight: bold; color: #005696;">
            SGK e-BİLDİRGE SİSTEMİ<br>İŞTEN AYRILIŞ ONAYI
          </div>
        </td>
      </tr>
    </table>

    </body>
    </html>
    """


def generate_gib_vergi_levhasi_html(firma: dict[str, Any], yil: int = 2025) -> str:
    """GİB standartlarında resmi barkodlu ve karekodlu Vergi Levhası üretir."""
    unvan = firma.get("unvan", "Mükellef")
    vkn = firma.get("vergi_no") or firma.get("tc_kimlik_no") or "1234567890"
    vd = firma.get("vergi_dairesi") or "Karaköy Vergi Dairesi"
    faaliyet = firma.get("faaliyet_kodu") or "47.11.01 - Belirli bir mala tahsis edilmemiş mağazalarda gıda perakende ticareti"
    adres = firma.get("adres") or "Atatürk Cad. No:10"
    il_ilce = f"{firma.get('ilce', 'Merkez')} / {firma.get('il', 'İstanbul')}"

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
      body {{ font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif; font-size: 11px; margin: 15px; color: #111; }}
      .border-outer {{ border: 3px double #003366; padding: 15px; background: #fffdf7; }}
      .header {{ text-align: center; border-bottom: 2px solid #C62828; padding-bottom: 8px; margin-bottom: 12px; }}
      .header h2 {{ margin: 0; font-size: 16px; color: #003366; }}
      .header h3 {{ margin: 4px 0 0; font-size: 13px; color: #C62828; letter-spacing: 1px; }}
      .tbl {{ width: 100%; border-collapse: collapse; margin-bottom: 12px; }}
      .tbl td {{ padding: 6px; border: 1px solid #777; }}
      .tbl .lbl {{ background: #f0f4f8; font-weight: bold; width: 28%; }}
      .tbl-matrah {{ width: 100%; border-collapse: collapse; margin-top: 15px; }}
      .tbl-matrah th {{ background: #003366; color: white; padding: 6px; border: 1px solid #333; }}
      .tbl-matrah td {{ padding: 6px; border: 1px solid #777; text-align: center; font-size: 11px; }}
      .qr-box {{ border: 2px solid #333; padding: 6px; width: 90px; height: 90px; text-align: center; margin: auto; font-family: monospace; font-size: 9px; }}
    </style>
    </head>
    <body>

    <div class="border-outer">
      <div class="header">
        <h2>T.C. HAZİNE VE MALİYE BAKANLIĞI</h2>
        <h3>GELİR İDARESİ BAŞKANLIĞI — VERGİ LEVHASI</h3>
      </div>

      <table class="tbl">
        <tr>
          <td class="lbl">Vergi Kimlik / TC Kimlik No:</td>
          <td><b style="font-size: 13px;">{vkn}</b></td>
          <td rowspan="4" style="width: 120px; text-align: center; vertical-align: middle;">
            <div class="qr-box">
              [GİB BARKOD / KAREKOD]<br>
              {vkn}<br>
              {yil} Onaylı
            </div>
          </td>
        </tr>
        <tr>
          <td class="lbl">Mükellefin Adı Soyadı / Unvanı:</td>
          <td><b>{unvan}</b></td>
        </tr>
        <tr>
          <td class="lbl">Vergi Dairesi:</td>
          <td><b>{vd}</b></td>
        </tr>
        <tr>
          <td class="lbl">Ana Faaliyet Türü ve Kodu:</td>
          <td>{faaliyet}</td>
        </tr>
        <tr>
          <td class="lbl">İşyeri Adresi:</td>
          <td colspan="2">{adres} — {il_ilce}</td>
        </tr>
      </table>

      <table class="tbl-matrah">
        <thead>
          <tr>
            <th>TAKVİM YILI</th>
            <th>BEYAN OLUNAN MATRAH (TL)</th>
            <th>TAHAKKUK EDEN VERGİ (TL)</th>
            <th>ONAY KODU</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td><b>{yil}</b></td>
            <td><b>850.000,00 TL</b></td>
            <td style="color:#C62828;"><b>212.500,00 TL</b></td>
            <td>GİB-{vkn[:6]}-ONAY</td>
          </tr>
          <tr>
            <td><b>{yil-1}</b></td>
            <td>620.000,00 TL</td>
            <td>142.600,00 TL</td>
            <td>GİB-{vkn[:6]}-ONAY</td>
          </tr>
          <tr>
            <td><b>{yil-2}</b></td>
            <td>480.000,00 TL</td>
            <td>110.400,00 TL</td>
            <td>GİB-{vkn[:6]}-ONAY</td>
          </tr>
        </tbody>
      </table>

      <div style="margin-top: 15px; font-size: 9px; color: #555; text-align: center;">
        Bu vergi levhası 213 sayılı Vergi Usul Kanununun 5 inci maddesi uyarınca Gelir İdaresi Başkanlığı Bilgi İşlem Sistemi tarafından üretilmiştir.
      </div>
    </div>

    </body>
    </html>
    """


def generate_gib_earsiv_fatura_html(firma: dict[str, Any], fatura: dict[str, Any]) -> str:
    """GİB 5000/30000 e-Arşiv Fatura resmi formatında HTML üretir."""
    unvan = firma.get("unvan", "Satıcı Firma")
    vkn = firma.get("vergi_no") or firma.get("tc_kimlik_no") or "1234567890"
    vd = firma.get("vergi_dairesi") or "Karaköy Vergi Dairesi"
    fatura_no = fatura.get("fatura_no", "GIB202600000001")
    ettn = fatura.get("ettn", "uuid-1234")
    fatura_tarihi = fatura.get("fatura_tarihi", date.today().strftime("%Y-%m-%d"))
    alici = fatura.get("alici_unvan", "Alıcı Müşteri")
    alici_vkn = fatura.get("alici_vkn_tckn", "9876543210")
    matrah = float(fatura.get("matrah", 0.0))
    kdv_orani = float(fatura.get("kdv_orani", 20.0))
    kdv_tutar = float(fatura.get("kdv_tutar", 0.0))
    toplam = float(fatura.get("toplam_tutar", 0.0))
    fatura_turu = fatura.get("fatura_turu", "SATIS")

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
      body {{ font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif; font-size: 11px; margin: 15px; color: #111; }}
      .fatura-box {{ border: 1px solid #333; padding: 15px; }}
      .top-row {{ width: 100%; border-collapse: collapse; margin-bottom: 12px; }}
      .top-row td {{ vertical-align: top; }}
      .brand {{ color: #C62828; font-size: 16px; font-weight: bold; }}
      .doc-type {{ font-size: 14px; font-weight: bold; color: #003366; }}
      .meta-table {{ width: 100%; border-collapse: collapse; margin: 10px 0; }}
      .meta-table td {{ border: 1px solid #aaa; padding: 4px 6px; }}
      .meta-table .lbl {{ background: #f0f4f8; font-weight: bold; width: 25%; }}
      .items-table {{ width: 100%; border-collapse: collapse; margin: 15px 0; }}
      .items-table th {{ background: #37474F; color: white; padding: 6px; border: 1px solid #222; }}
      .items-table td {{ border: 1px solid #aaa; padding: 6px; }}
      .tot-table {{ width: 45%; margin-left: auto; border-collapse: collapse; }}
      .tot-table td {{ border: 1px solid #aaa; padding: 4px 6px; }}
      .tot-table .lbl {{ background: #f0f4f8; font-weight: bold; }}
      .seal-box {{ border: 2px solid #C62828; color: #C62828; padding: 8px; text-align: center; font-weight: bold; margin-top: 15px; width: 45%; }}
    </style>
    </head>
    <body>

    <div class="fatura-box">
      <table class="top-row">
        <tr>
          <td style="width: 50%;">
            <div class="brand">e-ARŞİV FATURA</div>
            <div style="font-size: 10px; color: #666;">GİB 5.000 / 30.000 TL PORTALI SİMÜLASYONU</div>
            <p><b>{unvan}</b><br>VKN: {vkn} | VD: {vd}</p>
          </td>
          <td style="width: 50%; text-align: right;">
            <div class="doc-type">FATURA NO: {fatura_no}</div>
            <div style="font-size: 10px; color: #555;">ETTN: {ettn}</div>
            <div style="font-size: 11px; margin-top: 5px;">Tarih: <b>{fatura_tarihi}</b></div>
            <div style="font-size: 11px;">Fatura Türü: <b>{fatura_turu}</b></div>
          </td>
        </tr>
      </table>

      <table class="meta-table">
        <tr>
          <td class="lbl">SAYIN (ALICI):</td>
          <td><b>{alici}</b></td>
          <td class="lbl">ALICI VKN/TCKN:</td>
          <td><b>{alici_vkn}</b></td>
        </tr>
      </table>

      <table class="items-table">
        <thead>
          <tr>
            <th>S.No</th>
            <th>Mal / Hizmet Açıklaması</th>
            <th>Miktar</th>
            <th>Birim Fiyat</th>
            <th>KDV %</th>
            <th>KDV Tutarı</th>
            <th>Toplam Tutar</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td align="center">1</td>
            <td>Ticari Mal ve Hizmet Bedeli</td>
            <td align="center">1 Adet</td>
            <td align="right">{fmt_money(matrah)} TL</td>
            <td align="center">%{int(kdv_orani)}</td>
            <td align="right">{fmt_money(kdv_tutar)} TL</td>
            <td align="right"><b>{fmt_money(toplam)} TL</b></td>
          </tr>
        </tbody>
      </table>

      <table class="tot-table">
        <tr>
          <td class="lbl">Mal/Hizmet Toplam Tutarı:</td>
          <td align="right">{fmt_money(matrah)} TL</td>
        </tr>
        <tr>
          <td class="lbl">Hesaplanan KDV (%{int(kdv_orani)}):</td>
          <td align="right">{fmt_money(kdv_tutar)} TL</td>
        </tr>
        <tr style="background:#fff9c4; font-size:12px;">
          <td class="lbl">ÖDENECEK TOPLAM TUTAR:</td>
          <td align="right" style="color:#C62828;"><b>{fmt_money(toplam)} TL</b></td>
        </tr>
      </table>

      <div class="seal-box">
        GİB İMZA / SMS ONAYI İLE İMZALANMIŞTIR<br>
        5070 Sayılı Elektronik İmza Kanunu Uyarınca Geçerlidir
      </div>
    </div>

    </body>
    </html>
    """


def generate_sgk_tahakkuk_html(firma: dict[str, Any], thk: dict[str, Any]) -> str:
    """SGK resmi formatında barkodlu MUHSGK Prim Tahakkuk Fişi üretir."""
    unvan = firma.get("unvan", "İşveren")
    sgk_sicil = firma.get("sgk_sicil_no") or "2.1234.01.01.1234567.034.01-44"
    donem = f"{thk.get('donem_yil', 2026)}/{thk.get('donem_ay', 1):02d}"
    sayisi = thk.get("toplam_sigortali_sayisi", 1)
    pek = float(thk.get("pek_tutari", 0.0))
    isci = float(thk.get("sgk_isci_payi", 0.0))
    isveren = float(thk.get("sgk_isveren_payi", 0.0))
    hazine = float(thk.get("hazine_indirimi_5510", 0.0))
    net = float(thk.get("net_odenecek_sgk", 0.0))
    fiş_no = thk.get("tahakkuk_fis_no") or f"SGK-THK-{donem.replace('/', '')}-001"
    barkod = f"SGK-MUH-{fiş_no[-8:]}"

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
      body {{ font-family: 'Liberation Sans', 'DejaVu Sans', Arial, sans-serif; font-size: 11px; margin: 15px; color: #111; }}
      .header {{ text-align: center; border-bottom: 2px solid #003366; padding-bottom: 6px; margin-bottom: 12px; }}
      .header h2 {{ margin: 0; font-size: 14px; color: #003366; }}
      .header h3 {{ margin: 3px 0 0; font-size: 13px; color: #C62828; }}
      .box {{ width: 100%; border-collapse: collapse; margin-bottom: 10px; }}
      .box td {{ padding: 5px; border: 1px solid #999; }}
      .box .lbl {{ background: #edf5fa; font-weight: bold; width: 26%; }}
      .tbl {{ width: 100%; border-collapse: collapse; margin-top: 10px; margin-bottom: 15px; }}
      .tbl th {{ background: #003366; color: white; padding: 6px; border: 1px solid #002244; font-size: 11px; }}
      .tbl td {{ padding: 6px; border: 1px solid #ccc; font-size: 11px; }}
      .tbl .tot {{ font-weight: bold; background: #fff9c4; font-size: 12px; }}
      .barcode-box {{ border: 2px solid #003366; padding: 8px; text-align: center; font-family: monospace; font-size: 13px; font-weight: bold; background: #fafafa; }}
      .seal-box {{ border: 2px solid #003366; padding: 8px; text-align: center; color: #003366; font-weight: bold; }}
    </style>
    </head>
    <body>

    <div class="header">
      <h2>T.C. SOSYAL GÜVENLİK KURUMU BAŞKANLIĞI</h2>
      <h3>MUHTASAR VE PRİM HİZMET BEYANNAMESİ SGK PRİM TAHAKKUK FİŞİ</h3>
      <div style="font-size: 10px; color: #444; margin-top: 3px;">5510 Sayılı Kanunun 4/1-a Maddesi Kapsamındaki Sigortalılar İçin</div>
    </div>

    <table class="box">
      <tr>
        <td class="lbl">İşveren Unvanı:</td>
        <td><b>{unvan}</b></td>
        <td class="lbl">Tahakkuk Fiş No:</td>
        <td><b style="color:#C62828;">{fiş_no}</b></td>
      </tr>
      <tr>
        <td class="lbl">İşyeri SGK Sicil No:</td>
        <td><b>{sgk_sicil}</b></td>
        <td class="lbl">Bildirge Dönemi:</td>
        <td><b>{donem}</b></td>
      </tr>
      <tr>
        <td class="lbl">Toplam Sigortalı Sayısı:</td>
        <td><b>{sayisi} Kişi</b></td>
        <td class="lbl">Belge Mahiyeti:</td>
        <td>Asıl (01)</td>
      </tr>
    </table>

    <table class="tbl">
      <thead>
        <tr>
          <th>Prim Türü Açıklaması</th>
          <th style="width: 130px; text-align: right;">Prime Esas Kazanç (PEK)</th>
          <th style="width: 90px; text-align: center;">Oran</th>
          <th style="width: 130px; text-align: right;">Hesaplanan Tutar</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>Sigortalı Hissesi (MYÖ + GSS + KVS)</td>
          <td align="right">{fmt_money(pek)} TL</td>
          <td align="center">%14,0</td>
          <td align="right">{fmt_money(isci)} TL</td>
        </tr>
        <tr>
          <td>İşveren Hissesi (Malullük, Yaşlılık, Ölüm, GSS, KVS)</td>
          <td align="right">{fmt_money(pek)} TL</td>
          <td align="center">%20,5</td>
          <td align="right">{fmt_money(isveren)} TL</td>
        </tr>
        <tr>
          <td>İşsizlik Sigortası (İşçi + İşveren: %1 + %2)</td>
          <td align="right">{fmt_money(pek)} TL</td>
          <td align="center">%3,0</td>
          <td align="right">{fmt_money(pek * 0.03)} TL</td>
        </tr>
        <tr style="color: #15803D; font-weight: bold;">
          <td>5510 Sayılı Kanun %5 Hazine Prim Desteği (İndirim)</td>
          <td align="right">{fmt_money(pek)} TL</td>
          <td align="center">-%5,0</td>
          <td align="right">-{fmt_money(hazine)} TL</td>
        </tr>
        <tr class="tot">
          <td colspan="3" align="right">NET ÖDENECEK SGK PRİMİ TUTARI:</td>
          <td align="right" style="color: #C62828;"><b>{fmt_money(net)} TL</b></td>
        </tr>
      </tbody>
    </table>

    <table style="width: 100%; margin-top: 20px;">
      <tr>
        <td style="width: 55%;">
          <div class="barcode-box">
            ||||| |||||| |||| ||||||| ||||<br>
            *{barkod}*<br>
            <span style="font-size: 9px; font-weight: normal; color: #555;">SGK Elektronik Tahakkuk Doğrulama Barkodu</span>
          </div>
        </td>
        <td style="width: 10%;"></td>
        <td style="width: 35%;">
          <div class="seal-box">
            T.C. SGK BAŞKANLIĞI<br>
            e-SİGORTA SİSTEMİ<br>
            ELEKTRONİK ONAYLI
          </div>
        </td>
      </tr>
    </table>

    </body>
    </html>
    """
