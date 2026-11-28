"""Akıllı SMMM Muhasebe Fişi Motoru: Şablonlar, Canlı Denetim ve Ters Kayıt."""
from __future__ import annotations

from typing import Any

from zirvepardus.db.repository import Repository


_DEFAULT_ACCOUNTS: dict[str, tuple[str, str, float]] = {
    "100.01": ("Merkez Kasa", "AKTIF", 0.0),
    "102.01": ("Bankalar Vadesiz TL", "AKTIF", 0.0),
    "108.01": ("Kredi Kartı POS Alacakları", "AKTIF", 0.0),
    "120.01": ("Yurt İçi Alıcılar", "AKTIF", 0.0),
    "190.01": ("Devreden KDV", "AKTIF", 0.0),
    "191.01": ("%1 İndirilecek KDV", "AKTIF", 1.0),
    "191.10": ("%10 İndirilecek KDV", "AKTIF", 10.0),
    "191.20": ("%20 İndirilecek KDV", "AKTIF", 20.0),
    "300.01": ("Banka Kredileri Anapara", "PASIF", 0.0),
    "320.01": ("Yurt İçi Satıcılar", "PASIF", 0.0),
    "335.01": ("Personele Borçlar", "PASIF", 0.0),
    "360.01": ("Ödenecek Gelir & Stopaj Vergileri", "PASIF", 0.0),
    "360.02": ("Ödenecek KDV", "PASIF", 0.0),
    "361.01": ("Ödenecek Sosyal Güvenlik Kesintileri", "PASIF", 0.0),
    "391.20": ("%20 Hesaplanan KDV", "PASIF", 20.0),
    "689.01": ("Diğer Olağandışı Gider ve Zararlar", "GIDER", 0.0),
    "770.01": ("Genel Yönetim Giderleri", "GIDER", 0.0),
    "780.01": ("Finansman Giderleri", "GIDER", 0.0),
}

SMMM_SABLONLAR: list[tuple[str, str, str, str]] = [
    ("KIRA", "Kira Stopaj Tahakkuku (770 / 360 / 320)", "MAHSUP", "Aylık işyeri kira tahakkuku (%20 GV Stopajı)"),
    ("OFIS", "Ofis Gideri (%20 KDV)", "TEDIYE", "KDV dahil genel yönetim gideri ödemesi"),
    ("EFT_IN", "Banka EFT Tahsilatı (102 / 120)", "TAHSIL", "Müşteriden banka havale/EFT tahsilatı"),
    ("KASA_OUT", "Kasa Tediyesi (320 / 100)", "TEDIYE", "Satıcıya kasadan nakit tediye"),
    ("MAAS", "Ücret & SGK Bordro Tahakkuku (770 / 360 / 361 / 335)", "MAHSUP", "Personel ücret ve SGK işveren payı tahakkuku"),
    ("KDV_TAHAKKUK", "Ay Sonu KDV Mahsubu (391 / 191 / 360)", "MAHSUP", "Ay sonu KDV hesaplanan-indirilecek mahsubu"),
    ("KREDI_TAKSIT", "Banka Kredi Taksit Ödemesi (300 / 780 / 102)", "MAHSUP", "Kredi anapara ve faiz taksit ödemesi"),
    ("POS_TAHSIL", "POS Kredi Kartı Tahsilatı (102 / 780 / 108)", "MAHSUP", "POS blokeli satışın komisyonlu banka çözümü"),
]


def ensure_smmm_account(repo: Repository, firma_id: int, kod: str) -> dict[str, Any] | None:
    """Hesap planında yoksa standart SMMM alt hesabını otomatik açar."""
    hesap = repo.get_hesap(firma_id, kod)
    if hesap is not None:
        return hesap
    meta = _DEFAULT_ACCOUNTS.get(kod)
    if meta is None:
        return None
    ad, tip, kdv = meta
    repo.upsert_hesap(firma_id, kod, ad, tip=tip, detay=1, kdv_orani=kdv)
    return repo.get_hesap(firma_id, kod)


def build_smmm_template_rows(
    repo: Repository,
    firma_id: int,
    sablon_key: str,
    tutar: float = 12000.0,
) -> dict[str, Any]:
    """Seçilen SMMM fiş şablonu için dengeli yevmiye satırları üretir."""
    tutar = round(max(float(tutar), 0.01), 2)
    meta_map = {k: (ad, ft, acik) for k, ad, ft, acik in SMMM_SABLONLAR}
    if sablon_key not in meta_map:
        raise ValueError(f"Bilinmeyen SMMM şablonu: {sablon_key}")

    _, fis_turu, aciklama = meta_map[sablon_key]
    raw_rows: list[tuple[str, str, float, float]] = []

    if sablon_key == "KIRA":
        stopaj = round(tutar * 0.20, 2)
        net = round(tutar - stopaj, 2)
        raw_rows = [
            ("770.01", "Brüt İşyeri Kira Gideri", tutar, 0.0),
            ("360.01", "%20 Kira Gelir Vergisi Stopajı", 0.0, stopaj),
            ("320.01", "Net Ödenecek Kira Bedeli", 0.0, net),
        ]
    elif sablon_key == "OFIS":
        matrah = round(tutar / 1.20, 2)
        kdv = round(tutar - matrah, 2)
        raw_rows = [
            ("770.01", "Ofis & Kırtasiye Gideri (Matrah)", matrah, 0.0),
            ("191.20", "%20 İndirilecek KDV", kdv, 0.0),
            ("100.01", "Kasadan Nakit Ödeme", 0.0, tutar),
        ]
    elif sablon_key == "EFT_IN":
        raw_rows = [
            ("102.01", "Banka Gelen Havale/EFT", tutar, 0.0),
            ("120.01", "Müşteri Cari Hesap Tahsilatı", 0.0, tutar),
        ]
    elif sablon_key == "KASA_OUT":
        raw_rows = [
            ("320.01", "Satıcı Cari Hesap Ödemesi", tutar, 0.0),
            ("100.01", "Kasadan Nakit Tediye", 0.0, tutar),
        ]
    elif sablon_key == "MAAS":
        toplam_maliyet = round(tutar * 1.175, 2)
        vergi = round(tutar * 0.135, 2)
        sgk = round(tutar * 0.325, 2)
        net_ucret = round(toplam_maliyet - vergi - sgk, 2)
        raw_rows = [
            ("770.01", "Brüt Ücret ve SGK İşveren Gideri", toplam_maliyet, 0.0),
            ("360.01", "Ücret Gelir & Damga Vergisi", 0.0, vergi),
            ("361.01", "Ödenecek SGK İşçi + İşveren Primi", 0.0, sgk),
            ("335.01", "Personele Ödenecek Net Ücret", 0.0, net_ucret),
        ]
    elif sablon_key == "KDV_TAHAKKUK":
        ind_kdv = round(tutar * 0.80, 2)
        odenecek_kdv = round(tutar - ind_kdv, 2)
        raw_rows = [
            ("391.20", "Hesaplanan KDV Mahsubu", tutar, 0.0),
            ("191.20", "İndirilecek KDV Mahsubu", 0.0, ind_kdv),
            ("360.02", "Ödenecek KDV Tahakkuku", 0.0, odenecek_kdv),
        ]
    elif sablon_key == "KREDI_TAKSIT":
        anapara = round(tutar * 0.85, 2)
        faiz = round(tutar - anapara, 2)
        raw_rows = [
            ("300.01", "Banka Kredisi Anapara Ödemesi", anapara, 0.0),
            ("780.01", "Kredi Taksit Faiz Gideri", faiz, 0.0),
            ("102.01", "Banka Hesabından Taksit Çıkışı", 0.0, tutar),
        ]
    elif sablon_key == "POS_TAHSIL":
        net_banka = round(tutar * 0.98, 2)
        komisyon = round(tutar - net_banka, 2)
        raw_rows = [
            ("102.01", "POS Çözümü Banka Hesabına Geçen", net_banka, 0.0),
            ("780.01", "%2 POS Banka Komisyon Gideri", komisyon, 0.0),
            ("108.01", "POS Bekleyen Kredi Kartı Mahsubu", 0.0, tutar),
        ]

    satirlar: list[dict[str, Any]] = []
    for kod, row_acik, borc, alacak in raw_rows:
        hesap = ensure_smmm_account(repo, firma_id, kod)
        satirlar.append(
            {
                "hesap_kodu": kod,
                "hesap_adi": hesap["ad"] if hesap else "",
                "aciklama": row_acik,
                "borc": borc,
                "alacak": alacak,
            }
        )

    return {
        "sablon": sablon_key,
        "fis_turu": fis_turu,
        "aciklama": aciklama,
        "satirlar": satirlar,
    }


def audit_voucher_rows(
    repo: Repository,
    firma_id: int,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    """Fiş satırlarını SMMM muhasebe ve mevzuat kurallarına göre canlı denetler."""
    hatalar: list[str] = []
    uyarilar: list[str] = []
    toplam_borc = 0.0
    toplam_alacak = 0.0
    aktif_satir = 0

    for idx, row in enumerate(rows, start=1):
        kod = str(row.get("hesap_kodu") or "").strip()
        borc = round(float(row.get("borc") or 0.0), 2)
        alacak = round(float(row.get("alacak") or 0.0), 2)
        if not kod and borc == 0.0 and alacak == 0.0:
            continue
        aktif_satir += 1
        toplam_borc = round(toplam_borc + borc, 2)
        toplam_alacak = round(toplam_alacak + alacak, 2)

        if not kod:
            hatalar.append(f"Satır {idx}: Hesap kodu boş bırakılmış.")
            continue

        hesap = repo.get_hesap(firma_id, kod)
        if hesap is None:
            hatalar.append(f"Satır {idx}: '{kod}' hesap planında tanımlı değil.")
        elif int(hesap.get("detay", 1)) == 0:
            hatalar.append(f"Satır {idx}: '{kod}' ana/kebir hesaptır, alt detay hesap seçin.")

        if borc > 0 and alacak > 0:
            hatalar.append(f"Satır {idx}: Aynı satırda hem borç hem alacak olamaz.")
        elif borc == 0 and alacak == 0:
            uyarilar.append(f"Satır {idx}: '{kod}' satırında tutar sıfır.")

        if kod.startswith("100") and max(borc, alacak) >= 7000.0:
            uyarilar.append(
                f"Satır {idx}: VUK 459 Tevsik Sınırı — 7.000 TL ve üzeri kasa işlemi ({kod}) banka üzerinden yapılmalıdır."
            )

    fark = round(abs(toplam_borc - toplam_alacak), 2)
    if aktif_satir == 0:
        uyarilar.append("Fişte henüz muhasebe satırı bulunmuyor.")
    elif fark > 0.01:
        hatalar.append(f"Borç/Alacak denk değil (Fark: {fark:,.2f} TL).")

    if hatalar:
        durum = "error"
        ozet = f"SMMM Denetim Hatası ({len(hatalar)}): {hatalar[0]}"
    elif uyarilar:
        durum = "warning"
        ozet = f"SMMM Denetim Uyarısı ({len(uyarilar)}): {uyarilar[0]}"
    else:
        durum = "ok"
        ozet = f"SMMM Denetim Tamam — {aktif_satir} satır dengeli, mevzuat uyarısı yok."

    return {
        "durum": durum,
        "hatalar": hatalar,
        "uyarilar": uyarilar,
        "toplam_borc": toplam_borc,
        "toplam_alacak": toplam_alacak,
        "fark": fark,
        "ozet": ozet,
    }


def create_ters_kayit_fisi(
    repo: Repository,
    firma_id: int,
    kaynak_fis_id: int,
    tarih: str | None = None,
) -> int:
    """Seçili yevmiye fişinin borç/alacak ters kaydını (iptal mahsubu) oluşturur."""
    kaynak = repo.get_muhasebe_fisi(kaynak_fis_id)
    if not kaynak:
        raise ValueError(f"Kaynak muhasebe fişi bulunamadı: {kaynak_fis_id}")

    ters_satirlar: list[dict[str, Any]] = []
    for s in kaynak.get("satirlar", []):
        kod = str(s.get("hesap_kodu") or "").strip()
        if not kod:
            continue
        ensure_smmm_account(repo, firma_id, kod)
        ters_satirlar.append(
            {
                "hesap_kodu": kod,
                "aciklama": f"Ters Kayıt — {s.get('aciklama') or ''}".strip(" —"),
                "borc": round(float(s.get("alacak") or 0.0), 2),
                "alacak": round(float(s.get("borc") or 0.0), 2),
            }
        )

    if not ters_satirlar:
        raise ValueError("Kaynak fişte ters kayıt üretilecek satır yok.")

    kaynak_acik = str(kaynak.get("aciklama") or "").strip()
    aciklama = f"TERS KAYIT (Fiş #{kaynak.get('fis_no', kaynak_fis_id)} İptali)"
    if kaynak_acik:
        aciklama = f"{aciklama} - {kaynak_acik}"

    return repo.save_muhasebe_fisi(
        firma_id=firma_id,
        fis_turu="MAHSUP",
        tarih=tarih or str(kaynak.get("tarih") or ""),
        aciklama=aciklama,
        satirlar=ters_satirlar,
    )
