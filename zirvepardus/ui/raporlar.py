"""Her modül için gömülebilir Raporlar Ekranı ve Genel Raporlar Merkezi modülü."""

from __future__ import annotations

from datetime import date
from typing import Any, Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.db.repository import Repository, fmt_money
from zirvepardus.ui.widgets import (
    FunctionKeyBar,
    HtmlReportDialog,
    build_report_html,
    export_table_to_csv,
)


def _in_date_range(val: Any, d1: str, d2: str) -> bool:
    s = str(val or "").strip()[:10]
    if not s:
        return True
    if d1 and s < d1:
        return False
    if d2 and s > d2:
        return False
    return True


def _matches_search(row_vals: list[Any], arama: str) -> bool:
    q = arama.strip().lower()
    if not q:
        return True
    return any(q in str(v or "").lower() for v in row_vals)


def _f(v: Any) -> float:
    try:
        return float(v or 0.0)
    except (TypeError, ValueError):
        return 0.0


# ---------------------------------------------------------------------------
# Modül Bazlı Rapor Üreticileri
# ---------------------------------------------------------------------------


def _rep_genel_yonetici(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    dash = repo.get_dashboard_summary(firma_id)
    cariler = repo.list_cariler(firma_id)
    stoklar = repo.list_stoklar(firma_id)
    faturalar = [f for f in repo.list_faturalar(firma_id) if _in_date_range(f.get("tarih"), d1, d2)]
    kasalar = repo.list_kasalar(firma_id)
    bankalar = repo.list_bankalar(firma_id)
    cekler = repo.list_cek_senetler(firma_id)
    personeller = repo.list_personeller(firma_id)
    demirbaslar = repo.list_demirbaslar(firma_id)

    cari_alacak = sum(max(_f(c.get("bakiye")), 0.0) for c in cariler)
    cari_borc = sum(abs(min(_f(c.get("bakiye")), 0.0)) for c in cariler)
    stok_degeri = sum(max(_f(s.get("miktar")), 0.0) * _f(s.get("alis_fiyati")) for s in stoklar)
    satis_ciro = sum(_f(f.get("genel_toplam")) for f in faturalar if str(f.get("tur", "")).upper().startswith("SATIS"))
    alis_tutar = sum(_f(f.get("genel_toplam")) for f in faturalar if str(f.get("tur", "")).upper().startswith("ALIS"))
    kasa_top = sum(_f(k.get("bakiye")) for k in kasalar)
    banka_top = sum(_f(b.get("bakiye")) for b in bankalar)
    cek_portfoy = sum(_f(c.get("tutar")) for c in cekler if str(c.get("durum", "")).upper() in ("PORTFOY", "PORTFOYDE", "TAHSILDE"))
    demirbas_net = sum(_f(d.get("alis_tutari")) - _f(d.get("birikmis_amortisman")) for d in demirbaslar)

    rows = [
        ["Kasa Nakit Mevcudu", f"{len(kasalar)} Kasa", fmt_money(kasa_top), "Likit Hazır Değerler"],
        ["Banka Mevduat Toplamı", f"{len(bankalar)} Hesap", fmt_money(banka_top), "Vadesiz / Ticari Hesaplar"],
        ["Ticari Alacaklar (Cari Borç Bakiyeleri)", f"{len(cariler)} Cari", fmt_money(cari_alacak), "Tahsil Edilecek"],
        ["Ticari Borçlar (Cari Alacak Bakiyeleri)", f"{len(cariler)} Cari", fmt_money(cari_borc), "Ödenecek"],
        ["Stok Envanter Maliyet Değeri", f"{len(stoklar)} Stok Kartı", fmt_money(stok_degeri), "Alış Fiyatı Bazlı"],
        ["Dönem Satış Faturaları Cirosu", f"{len(faturalar)} Fatura", fmt_money(satis_ciro), f"{d1} - {d2}"],
        ["Dönem Alış Faturaları Toplamı", f"{len(faturalar)} Fatura", fmt_money(alis_tutar), f"{d1} - {d2}"],
        ["Çek / Senet Portföyü", f"{len(cekler)} Evrak", fmt_money(cek_portfoy), "Portföy / Takipte"],
        ["Aktif Personel Kadrosu", f"{len(personeller)} Personel", fmt_money(sum(_f(p.get('brut_ucret')) for p in personeller)), "Aylık Brüt Ücret Toplamı"],
        ["Demirbaş Net Aktif Değeri", f"{len(demirbaslar)} Sabit Kıymet", fmt_money(demirbas_net), "Maliyet - Birikmiş Amortisman"],
    ]
    rows = [r for r in rows if _matches_search(r, arama)]
    kpis = [
        ("Toplam Hazır Değer", fmt_money(kasa_top + banka_top)),
        ("Net Cari Pozisyon", fmt_money(cari_alacak - cari_borc)),
        ("Dönem Satış Cirosu", fmt_money(satis_ciro)),
    ]
    return rows, kpis, f"Konsolide Yönetici Özeti • Net Nakit: {fmt_money(kasa_top + banka_top)} • Stok: {fmt_money(stok_degeri)}"


def _rep_genel_kdv_ozet(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    faturalar = [f for f in repo.list_faturalar(firma_id) if _in_date_range(f.get("tarih"), d1, d2)]
    hesaplanan_kdv = sum(_f(f.get("kdv_toplam")) for f in faturalar if "SATIS" in str(f.get("tur", "")).upper())
    indirilecek_kdv = sum(_f(f.get("kdv_toplam")) for f in faturalar if "ALIS" in str(f.get("tur", "")).upper())
    fark = hesaplanan_kdv - indirilecek_kdv
    rows = [
        ["Hesaplanan KDV (Satışlar)", str(sum(1 for f in faturalar if "SATIS" in str(f.get("tur", "")).upper())), fmt_money(hesaplanan_kdv)],
        ["İndirilecek KDV (Alışlar)", str(sum(1 for f in faturalar if "ALIS" in str(f.get("tur", "")).upper())), fmt_money(indirilecek_kdv)],
        ["Net KDV Pozisyonu (Ödenecek / Devreden)", "-", fmt_money(fark)],
    ]
    rows = [r for r in rows if _matches_search(r, arama)]
    durum = "Ödenecek KDV" if fark > 0 else "Sonraki Döneme Devreden KDV"
    return rows, [("Hesaplanan KDV", fmt_money(hesaplanan_kdv)), ("İndirilecek KDV", fmt_money(indirilecek_kdv)), (durum, fmt_money(abs(fark)))], f"{durum}: {fmt_money(abs(fark))}"


def _rep_cari_bakiye(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    top_borc = 0.0
    top_alacak = 0.0
    for c in repo.list_cariler(firma_id, arama):
        bak = _f(c.get("bakiye"))
        borc = max(bak, 0.0)
        alacak = abs(min(bak, 0.0))
        top_borc += borc
        top_alacak += alacak
        durum = "Borçlu" if bak > 0.005 else ("Alacaklı" if bak < -0.005 else "Kapalı")
        rows.append([
            c.get("kod", ""),
            c.get("unvan", ""),
            c.get("tip", "ALICI"),
            c.get("vergi_no") or c.get("tc_kimlik_no") or "-",
            fmt_money(borc),
            fmt_money(alacak),
            fmt_money(abs(bak)),
            durum,
        ])
    return rows, [("Toplam Cari", str(len(rows))), ("Toplam Borç (Alacağımız)", fmt_money(top_borc)), ("Toplam Alacak (Borcumuz)", fmt_money(top_alacak))], f"Net Bakiye: {fmt_money(top_borc - top_alacak)}"


def _rep_cari_risk_limit(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    asim_say = 0
    for c in repo.list_cariler(firma_id, arama):
        bak = _f(c.get("bakiye"))
        lim = _f(c.get("risk_limiti"))
        kalan = lim - bak if lim > 0 else 0.0
        durum = "⚠️ LİMİT AŞIMI" if (lim > 0 and bak > lim) else ("Normal" if lim > 0 else "Limitsiz")
        if lim > 0 and bak > lim:
            asim_say += 1
        rows.append([c.get("kod", ""), c.get("unvan", ""), fmt_money(lim), fmt_money(bak), fmt_money(kalan), durum])
    return rows, [("İncelenen Cari", str(len(rows))), ("Risk Limiti Aşan", str(asim_say)), ("Toplam Bakiye", fmt_money(sum(_f(c.get("bakiye")) for c in repo.list_cariler(firma_id, arama))))], f"Risk Limiti Aşan Cari Sayısı: {asim_say}"


def _rep_cari_babs(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    for c in repo.list_cariler(firma_id, arama):
        ekstre = [e for e in repo.get_cari_ekstre(c["id"]) if _in_date_range(e.get("tarih"), d1, d2)]
        borc = sum(_f(e.get("borc")) for e in ekstre)
        alacak = sum(_f(e.get("alacak")) for e in ekstre)
        if borc == 0 and alacak == 0:
            continue
        rows.append([c.get("kod", ""), c.get("unvan", ""), c.get("vergi_no") or c.get("tc_kimlik_no") or "-", str(len(ekstre)), fmt_money(borc), fmt_money(alacak), fmt_money(borc - alacak)])
    return rows, [("Hareketli Cari", str(len(rows))), ("Dönem Borç", fmt_money(sum(_f(r[4].replace(".", "").replace(",", ".")) for r in rows) if rows else 0.0)), ("Dönem Alacak", fmt_money(sum(_f(r[5].replace(".", "").replace(",", ".")) for r in rows) if rows else 0.0))], f"Dönem Hareket Özeti ({d1} - {d2})"


def _rep_stok_envanter(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    top_maliyet = 0.0
    top_satis = 0.0
    for s in repo.list_stoklar(firma_id, arama):
        mik = _f(s.get("miktar"))
        alis = _f(s.get("alis_fiyati"))
        satis = _f(s.get("satis_fiyati"))
        m_tut = mik * alis
        s_tut = mik * satis
        top_maliyet += m_tut
        top_satis += s_tut
        rows.append([s.get("kod", ""), s.get("ad", ""), s.get("grup", "-"), s.get("birim", "ADET"), f"{mik:,.2f}", fmt_money(alis), fmt_money(m_tut), fmt_money(s_tut)])
    return rows, [("Stok Kartı", str(len(rows))), ("Maliyet Değeri", fmt_money(top_maliyet)), ("Potansiyel Satış", fmt_money(top_satis))], f"Toplam Envanter Maliyeti: {fmt_money(top_maliyet)}"


def _rep_stok_kritik(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    for s in repo.list_stoklar(firma_id, arama):
        mik = _f(s.get("miktar"))
        asgari = _f(s.get("asgari_stok"))
        if asgari > 0 and mik <= asgari:
            rows.append([s.get("kod", ""), s.get("ad", ""), s.get("birim", "ADET"), f"{mik:,.2f}", f"{asgari:,.2f}", f"{asgari - mik:,.2f}", "⚠️ KRİTİK"])
    return rows, [("Kritik Stok Sayısı", str(len(rows))), ("Acil Sipariş Gereken", str(len(rows))), ("Durum", "Uyarı" if rows else "Yeterli")], f"Asgari seviye altındaki stok sayısı: {len(rows)}"


def _rep_fatura_liste(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    top_matrah = 0.0
    top_kdv = 0.0
    top_genel = 0.0
    for f in repo.list_faturalar(firma_id):
        if not _in_date_range(f.get("tarih"), d1, d2):
            continue
        r = [
            f.get("tarih", ""),
            f.get("fatura_no", ""),
            f.get("tur", ""),
            f.get("cari_unvan") or f.get("unvan") or "-",
            fmt_money(_f(f.get("ara_toplam"))),
            fmt_money(_f(f.get("kdv_toplam"))),
            fmt_money(_f(f.get("genel_toplam"))),
        ]
        if _matches_search(r, arama):
            rows.append(r)
            top_matrah += _f(f.get("ara_toplam"))
            top_kdv += _f(f.get("kdv_toplam"))
            top_genel += _f(f.get("genel_toplam"))
    return rows, [("Fatura Adedi", str(len(rows))), ("KDV Toplam", fmt_money(top_kdv)), ("Genel Toplam", fmt_money(top_genel))], f"Matrah: {fmt_money(top_matrah)} | KDV: {fmt_money(top_kdv)} | Genel: {fmt_money(top_genel)}"


def _rep_irsaliye_liste(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    top = 0.0
    for ir in repo.list_irsaliye_siparis(firma_id):
        if not _in_date_range(ir.get("tarih"), d1, d2):
            continue
        r = [ir.get("tarih", ""), ir.get("belge_no", ""), ir.get("belge_kategorisi", ""), ir.get("cari_unvan") or "-", ir.get("durum", "ACIK"), fmt_money(_f(ir.get("genel_toplam")))]
        if _matches_search(r, arama):
            rows.append(r)
            top += _f(ir.get("genel_toplam"))
    acik = sum(1 for r in rows if "ACIK" in str(r[4]).upper())
    return rows, [("Toplam Belge", str(len(rows))), ("Açık / Bekleyen", str(acik)), ("Toplam Tutar", fmt_money(top))], f"Toplam {len(rows)} irsaliye/sipariş belgesi"


def _rep_kasa_durum(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    top = 0.0
    for k in repo.list_kasalar(firma_id):
        r = [k.get("kod", ""), k.get("ad", ""), k.get("doviz_cinsi", "TRY"), fmt_money(_f(k.get("bakiye")))]
        if _matches_search(r, arama):
            rows.append(r)
            top += _f(k.get("bakiye"))
    return rows, [("Kasa Sayısı", str(len(rows))), ("Toplam Nakit", fmt_money(top)), ("Döviz", "TRY")], f"Toplam Kasa Mevcudu: {fmt_money(top)}"


def _rep_kasa_hareket(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    giris = 0.0
    cikis = 0.0
    for h in repo.list_kasa_hareketleri(firma_id):
        if not _in_date_range(h.get("tarih"), d1, d2):
            continue
        tutar = _f(h.get("tutar"))
        yon = str(h.get("islem_turu") or h.get("tur") or "")
        is_giris = any(w in yon.upper() for w in ("TAHSIL", "GIRIS", "DEVIR"))
        if is_giris:
            giris += tutar
        else:
            cikis += tutar
        r = [h.get("tarih", ""), h.get("kasa_adi") or "-", yon, h.get("aciklama") or "-", fmt_money(tutar if is_giris else 0.0), fmt_money(0.0 if is_giris else tutar)]
        if _matches_search(r, arama):
            rows.append(r)
    return rows, [("Hareket", str(len(rows))), ("Tahsilat (Giriş)", fmt_money(giris)), ("Tediye (Çıkış)", fmt_money(cikis))], f"Net Kasa Akışı: {fmt_money(giris - cikis)}"


def _rep_banka_durum(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    top = 0.0
    for b in repo.list_bankalar(firma_id):
        r = [b.get("kod", ""), b.get("banka_adi", ""), b.get("sube_adi", "-"), b.get("iban") or "-", b.get("doviz_cinsi", "TRY"), fmt_money(_f(b.get("bakiye")))]
        if _matches_search(r, arama):
            rows.append(r)
            top += _f(b.get("bakiye"))
    return rows, [("Banka Hesabı", str(len(rows))), ("Toplam Mevduat", fmt_money(top)), ("Durum", "Aktif")], f"Toplam Banka Bakiyesi: {fmt_money(top)}"


def _rep_banka_hareket(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    giris = 0.0
    cikis = 0.0
    for h in repo.list_banka_hareketleri(firma_id):
        if not _in_date_range(h.get("tarih"), d1, d2):
            continue
        tutar = _f(h.get("tutar"))
        tur = str(h.get("islem_turu") or h.get("tur") or "")
        is_g = any(w in tur.upper() for w in ("YATIR", "GELEN", "GIRIS", "DEVIR", "TAHSIL"))
        if is_g:
            giris += tutar
        else:
            cikis += tutar
        r = [h.get("tarih", ""), h.get("banka_adi") or "-", tur, h.get("aciklama") or "-", fmt_money(tutar if is_g else 0.0), fmt_money(0.0 if is_g else tutar)]
        if _matches_search(r, arama):
            rows.append(r)
    return rows, [("Hareket", str(len(rows))), ("Banka Giriş", fmt_money(giris)), ("Banka Çıkış", fmt_money(cikis))], f"Net Banka Akışı: {fmt_money(giris - cikis)}"


def _rep_cek_senet(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    top = 0.0
    for c in repo.list_cek_senetler(firma_id):
        if not _in_date_range(c.get("vade_tarihi"), d1, d2):
            continue
        r = [c.get("evrak_no", ""), c.get("evrak_turu", ""), c.get("yon", ""), c.get("vade_tarihi", ""), c.get("cari_unvan") or "-", c.get("durum", ""), fmt_money(_f(c.get("tutar")))]
        if _matches_search(r, arama):
            rows.append(r)
            top += _f(c.get("tutar"))
    return rows, [("Evrak Sayısı", str(len(rows))), ("Portföy Toplamı", fmt_money(top)), ("Vade Aralığı", f"{d1}..{d2}")], f"Toplam Çek/Senet Tutarı: {fmt_money(top)}"


def _rep_gelir_gider(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    gelir = 0.0
    gider = 0.0
    for g in repo.list_gelir_gider(firma_id):
        if not _in_date_range(g.get("tarih"), d1, d2):
            continue
        tut = _f(g.get("toplam_tutar") or g.get("tutar"))
        tur = str(g.get("tur", "")).upper()
        if "GELIR" in tur:
            gelir += tut
        else:
            gider += tut
        r = [g.get("tarih", ""), g.get("fis_no", ""), tur, g.get("kategori") or "-", g.get("aciklama") or "-", fmt_money(tut)]
        if _matches_search(r, arama):
            rows.append(r)
    return rows, [("Fiş Sayısı", str(len(rows))), ("Toplam Gelir", fmt_money(gelir)), ("Toplam Gider", fmt_money(gider))], f"Net Gelir-Gider Farkı: {fmt_money(gelir - gider)}"


def _rep_isletme(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    ozet = repo.get_isletme_hesabi_ozeti(firma_id)
    kar = _f(ozet.get("donem_kari"))
    zarar = _f(ozet.get("donem_zarari"))
    net_kz = kar if kar > 0 else -zarar
    rows = [
        ["Dönem Başı Emtia Mevcudu", fmt_money(_f(ozet.get("donem_basi_emtia"))), "Satılan Emtia (Hasılat)", fmt_money(_f(ozet.get("satilan_emtia")))],
        ["Dönem İçi Alınan Emtia", fmt_money(_f(ozet.get("alinan_emtia"))), "Diğer Hasılat / Hizmet Geliri", fmt_money(_f(ozet.get("diger_hasilat")))],
        ["Dönem İçi Giderler", fmt_money(_f(ozet.get("donem_giderleri"))), "Dönem Sonu Emtia Mevcudu", fmt_money(_f(ozet.get("donem_sonu_emtia")))],
        ["GİDERLER ARA TOPLAMI", fmt_money(_f(ozet.get("gider_toplam"))), "GELİRLER ARA TOPLAMI", fmt_money(_f(ozet.get("gelir_toplam")))],
        ["Dönem Kârı (Denge)", fmt_money(kar), "Dönem Zararı (Denge)", fmt_money(zarar)],
        ["İndirilecek KDV Toplamı", fmt_money(_f(ozet.get("indirilecek_kdv"))), "Hesaplanan KDV Toplamı", fmt_money(_f(ozet.get("hesaplanan_kdv")))],
    ]
    rows = [r for r in rows if _matches_search(r, arama)]
    kz_etiket = "Dönem Kârı" if net_kz >= 0 else "Dönem Zararı"
    return (
        rows,
        [
            ("Gider Toplamı", fmt_money(_f(ozet.get("gider_toplam")))),
            ("Gelir Toplamı", fmt_money(_f(ozet.get("gelir_toplam")))),
            (kz_etiket, fmt_money(abs(net_kz))),
        ],
        f"VUK 194 İşletme Hesabı Özeti • {kz_etiket}: {fmt_money(abs(net_kz))}",
    )


def _rep_isletme_yanyana(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    giderler = repo.list_isletme_kayitlari(firma_id, "GIDER", d1, d2)
    gelirler = repo.list_isletme_kayitlari(firma_id, "GELIR", d1, d2)
    if arama.strip():
        q = arama.strip().lower()
        giderler = [g for g in giderler if q in f"{g.get('belge_no','')} {g.get('cari_unvan','')} {g.get('aciklama','')} {g.get('islem_kodu','')}".lower()]
        gelirler = [g for g in gelirler if q in f"{g.get('belge_no','')} {g.get('cari_unvan','')} {g.get('aciklama','')} {g.get('islem_kodu','')}".lower()]
    n = max(len(giderler), len(gelirler))
    rows = []
    top_gid = 0.0
    top_gel = 0.0
    for i in range(n):
        gd = giderler[i] if i < len(giderler) else None
        gl = gelirler[i] if i < len(gelirler) else None
        if gd:
            top_gid += _f(gd.get("matrah_tutar"))
        if gl:
            top_gel += _f(gl.get("matrah_tutar"))
        rows.append([
            str(gd.get("sira_no", "")) if gd else "",
            gd.get("kayit_tarihi", "") if gd else "",
            gd.get("belge_no", "") if gd else "",
            (gd.get("aciklama") or gd.get("cari_unvan") or "-") if gd else "",
            fmt_money(_f(gd.get("matrah_tutar"))) if gd else "",
            str(gl.get("sira_no", "")) if gl else "",
            gl.get("kayit_tarihi", "") if gl else "",
            gl.get("belge_no", "") if gl else "",
            (gl.get("aciklama") or gl.get("cari_unvan") or "-") if gl else "",
            fmt_money(_f(gl.get("matrah_tutar"))) if gl else "",
        ])
    return (
        rows,
        [
            ("Gider Kayıt / Matrah", f"{len(giderler)} / {fmt_money(top_gid)}"),
            ("Gelir Kayıt / Matrah", f"{len(gelirler)} / {fmt_money(top_gel)}"),
            ("Fark (Gelir - Gider)", fmt_money(top_gel - top_gid)),
        ],
        f"Gelir & Gider Yan Yana Defter Dökümü ({d1} - {d2})",
    )


def _rep_isletme_sayfa_detay(sayfa_turu: str):
    def _builder(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
        rows = []
        top_m = 0.0
        top_k = 0.0
        top_t = 0.0
        for r in repo.list_isletme_kayitlari(firma_id, sayfa_turu, d1, d2):
            m = _f(r.get("matrah_tutar"))
            k = _f(r.get("kdv_tutar"))
            t = _f(r.get("toplam_tutar"))
            row = [
                str(r.get("sira_no", "")),
                r.get("kayit_tarihi", ""),
                r.get("belge_no") or "-",
                r.get("belge_turu") or "FT",
                r.get("alt_tur") or "-",
                r.get("islem_kodu") or r.get("hesap_kodu") or "-",
                r.get("cari_unvan") or "-",
                r.get("aciklama") or "-",
                fmt_money(m),
                f"%{_f(r.get('kdv_orani')):.0f}",
                fmt_money(k),
                fmt_money(t),
            ]
            if _matches_search(row, arama):
                rows.append(row)
                top_m += m
                top_k += k
                top_t += t
        etiket = "Gider" if sayfa_turu == "GIDER" else "Gelir"
        return (
            rows,
            [(f"{etiket} Matrahı", fmt_money(top_m)), ("KDV Toplamı", fmt_money(top_k)), ("Genel Toplam", fmt_money(top_t))],
            f"{etiket} Sayfası Detay Dökümü • {len(rows)} kayıt",
        )
    return _builder


def _rep_isletme_aylik(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    aylar: dict[str, dict[str, float]] = {}
    for tur in ("GIDER", "GELIR"):
        for r in repo.list_isletme_kayitlari(firma_id, tur, d1, d2):
            ay = str(r.get("kayit_tarihi", ""))[:7] or "Bilinmeyen"
            d = aylar.setdefault(ay, {"emtia": 0.0, "gider": 0.0, "ind_kdv": 0.0, "gelir": 0.0, "hes_kdv": 0.0})
            m = _f(r.get("matrah_tutar"))
            k = _f(r.get("kdv_tutar"))
            if tur == "GIDER":
                if r.get("alt_tur") == "MAL_ALIS":
                    d["emtia"] += m
                else:
                    d["gider"] += m
                d["ind_kdv"] += k
            else:
                d["gelir"] += m
                d["hes_kdv"] += k
    rows = []
    top_gel = 0.0
    top_gid = 0.0
    for ay in sorted(aylar.keys()):
        d = aylar[ay]
        g_top = d["emtia"] + d["gider"]
        fark = d["gelir"] - g_top
        net_kdv = d["hes_kdv"] - d["ind_kdv"]
        row = [
            ay,
            fmt_money(d["emtia"]),
            fmt_money(d["gider"]),
            fmt_money(d["ind_kdv"]),
            fmt_money(d["gelir"]),
            fmt_money(d["hes_kdv"]),
            fmt_money(fark),
            fmt_money(net_kdv),
        ]
        if _matches_search(row, arama):
            rows.append(row)
            top_gel += d["gelir"]
            top_gid += g_top
    return (
        rows,
        [("Dönem Geliri", fmt_money(top_gel)), ("Emtia+Gider Toplamı", fmt_money(top_gid)), ("Net Kâr/Zarar", fmt_money(top_gel - top_gid))],
        f"Aylık Gelir / Gider & KDV İcmali ({len(rows)} ay)",
    )


def _rep_isletme_kdv_analiz(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    gruplar: dict[tuple[str, float], dict[str, float]] = {}
    for tur in ("GIDER", "GELIR"):
        for r in repo.list_isletme_kayitlari(firma_id, tur, d1, d2):
            oran = round(_f(r.get("kdv_orani")), 2)
            key = (tur, oran)
            g = gruplar.setdefault(key, {"adet": 0.0, "matrah": 0.0, "kdv": 0.0, "toplam": 0.0})
            g["adet"] += 1
            g["matrah"] += _f(r.get("matrah_tutar"))
            g["kdv"] += _f(r.get("kdv_tutar"))
            g["toplam"] += _f(r.get("toplam_tutar"))
    rows = []
    ind_kdv = 0.0
    hes_kdv = 0.0
    for (tur, oran), g in sorted(gruplar.items(), key=lambda x: (x[0][0], x[0][1])):
        etiket = "GİDER (İndirilecek KDV)" if tur == "GIDER" else "GELİR (Hesaplanan KDV)"
        row = [etiket, f"%{oran:.0f}", str(int(g["adet"])), fmt_money(g["matrah"]), fmt_money(g["kdv"]), fmt_money(g["toplam"])]
        if _matches_search(row, arama):
            rows.append(row)
            if tur == "GIDER":
                ind_kdv += g["kdv"]
            else:
                hes_kdv += g["kdv"]
    return (
        rows,
        [("İndirilecek KDV", fmt_money(ind_kdv)), ("Hesaplanan KDV", fmt_money(hes_kdv)), ("Ödenecek/Devreden KDV", fmt_money(hes_kdv - ind_kdv))],
        "KDV Oranlarına Göre Matrah & KDV Analizi",
    )


def _rep_isletme_kod_dagilim(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    gruplar: dict[tuple[str, str], dict[str, float]] = {}
    for tur in ("GIDER", "GELIR"):
        for r in repo.list_isletme_kayitlari(firma_id, tur, d1, d2):
            kod = (r.get("islem_kodu") or r.get("hesap_kodu") or r.get("alt_tur") or "GENEL").strip()
            key = (tur, kod)
            g = gruplar.setdefault(key, {"adet": 0.0, "matrah": 0.0, "kdv": 0.0, "toplam": 0.0})
            g["adet"] += 1
            g["matrah"] += _f(r.get("matrah_tutar"))
            g["kdv"] += _f(r.get("kdv_tutar"))
            g["toplam"] += _f(r.get("toplam_tutar"))
    rows = []
    for (tur, kod), g in sorted(gruplar.items()):
        row = ["Gider" if tur == "GIDER" else "Gelir", kod, str(int(g["adet"])), fmt_money(g["matrah"]), fmt_money(g["kdv"]), fmt_money(g["toplam"])]
        if _matches_search(row, arama):
            rows.append(row)
    return rows, [("Grup Sayısı", str(len(rows))), ("Toplam Kayıt", str(sum(int(r[2]) for r in rows))), ("Dönem", f"{d1}..{d2}")], "İşlem / Hesap Kodu Bazlı Dağılım"


def _rep_mizan(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    tb = 0.0
    ta = 0.0
    tbb = 0.0
    tab = 0.0
    for m in repo.get_mizan(firma_id, bas_tarih=d1, bit_tarih=d2, sadece_hareket_gorenler=True):
        b = _f(m.get("borc"))
        a = _f(m.get("alacak"))
        bb = _f(m.get("borc_bakiye"))
        ab = _f(m.get("alacak_bakiye"))
        r = [m.get("kod", ""), m.get("ad", ""), fmt_money(b), fmt_money(a), fmt_money(bb), fmt_money(ab)]
        if _matches_search(r, arama):
            rows.append(r)
            if int(m.get("detay", 1)) == 1:
                tb += b
                ta += a
                tbb += bb
                tab += ab
    return (
        rows,
        [("Hesap Sayısı", str(len(rows))), ("Borç / Alacak", f"{fmt_money(tb)} / {fmt_money(ta)}"), ("Bakiye (B / A)", f"{fmt_money(tbb)} / {fmt_money(tab)}")],
        f"Mizan Denkliği Farkı: {fmt_money(tb - ta)} • Tarih: {d1} - {d2}",
    )


def _rep_kebir_mizan(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    tb = ta = 0.0
    for m in repo.get_mizan(firma_id, bas_tarih=d1, bit_tarih=d2, sadece_hareket_gorenler=True):
        kod = str(m.get("kod", ""))
        if "." in kod:
            continue
        b = _f(m.get("borc"))
        a = _f(m.get("alacak"))
        bb = _f(m.get("borc_bakiye"))
        ab = _f(m.get("alacak_bakiye"))
        r = [kod, m.get("ad", ""), fmt_money(b), fmt_money(a), fmt_money(bb), fmt_money(ab)]
        if _matches_search(r, arama):
            rows.append(r)
            tb += b
            ta += a
    return rows, [("Kebir Hesap", str(len(rows))), ("Borç Toplamı", fmt_money(tb)), ("Alacak Toplamı", fmt_money(ta))], f"3 Haneli Ana Hesap (Kebir) Mizanı ({d1} - {d2})"


def _rep_bilanco(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    bl = repo.get_bilanco(firma_id)
    aktif_list = [("I. DÖNEN VARLIKLAR", bl.get("top_donen", 0.0), True)]
    for ad, tut in bl.get("donen", []):
        aktif_list.append((f"  {ad}", tut, False))
    aktif_list.append(("II. DURAN VARLIKLAR", bl.get("top_duran", 0.0), True))
    for ad, tut in bl.get("duran", []):
        aktif_list.append((f"  {ad}", tut, False))
    aktif_list.append(("AKTİF (VARLIKLAR) TOPLAMI", bl.get("aktif_toplam", 0.0), True))

    pasif_list = [("I. KISA VADELİ YABANCI KAYNAKLAR", bl.get("top_kvyk", 0.0), True)]
    for ad, tut in bl.get("kvyk", []):
        pasif_list.append((f"  {ad}", tut, False))
    pasif_list.append(("II. UZUN VADELİ YABANCI KAYNAKLAR", bl.get("top_uvyk", 0.0), True))
    for ad, tut in bl.get("uvyk", []):
        pasif_list.append((f"  {ad}", tut, False))
    pasif_list.append(("III. ÖZ KAYNAKLAR", bl.get("top_ozkaynak", 0.0), True))
    for ad, tut in bl.get("ozkaynak", []):
        pasif_list.append((f"  {ad}", tut, False))
    pasif_list.append(("PASİF (KAYNAKLAR) TOPLAMI", bl.get("pasif_toplam", 0.0), True))

    n = max(len(aktif_list), len(pasif_list))
    rows = []
    for i in range(n):
        ak = aktif_list[i] if i < len(aktif_list) else ("", 0.0, False)
        ps = pasif_list[i] if i < len(pasif_list) else ("", 0.0, False)
        row = [ak[0], fmt_money(_f(ak[1])) if ak[0] else "", ps[0], fmt_money(_f(ps[1])) if ps[0] else ""]
        if _matches_search(row, arama):
            rows.append(row)
    ak_t = _f(bl.get("aktif_toplam"))
    ps_t = _f(bl.get("pasif_toplam"))
    return rows, [("Aktif Toplamı", fmt_money(ak_t)), ("Pasif Toplamı", fmt_money(ps_t)), ("Bilanço Farkı", fmt_money(ak_t - ps_t))], f"TDHP Bilanço (Aktif / Pasif Karşılaştırmalı)"


def _rep_gelir_tablosu(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    gt = repo.get_gelir_tablosu(firma_id, bas_tarih=d1, bit_tarih=d2)
    rows = []
    for kalem, tutar, is_bold in gt.get("satirlar", []):
        row = [kalem, "ANA KALEM" if is_bold else "Detay", fmt_money(_f(tutar))]
        if _matches_search(row, arama):
            rows.append(row)
    return (
        rows,
        [
            ("Net Satışlar", fmt_money(_f(gt.get("net_satislar")))),
            ("Faaliyet Kârı", fmt_money(_f(gt.get("faaliyet_kari")))),
            ("Dönem Net Kârı", fmt_money(_f(gt.get("donem_net_kari")))),
        ],
        f"TDHP Gelir Tablosu ({d1} - {d2}) • Yansıtılmamış 7xx: {fmt_money(_f(gt.get('yansitilmamis_7xx')))}",
    )


def _rep_yevmiye_satirlar(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    sql = """
        SELECT f.tarih, f.fis_no, f.fis_turu, s.hesap_kodu,
               COALESCE(h.ad, '') AS hesap_adi, s.aciklama, s.borc, s.alacak
        FROM muhasebe_fis_satirlari s
        JOIN muhasebe_fisleri f ON f.id = s.fis_id
        LEFT JOIN hesap_plani h ON h.firma_id = f.firma_id AND h.kod = s.hesap_kodu
        WHERE f.firma_id = ? AND f.tarih >= ? AND f.tarih <= ?
        ORDER BY f.tarih ASC, f.fis_no ASC, s.id ASC
    """
    rows = []
    tb = ta = 0.0
    for r in repo.conn.execute(sql, (firma_id, d1, d2)).fetchall():
        b = _f(r["borc"])
        a = _f(r["alacak"])
        row = [r["tarih"], str(r["fis_no"]), r["fis_turu"], r["hesap_kodu"], r["hesap_adi"], r["aciklama"] or "-", fmt_money(b), fmt_money(a)]
        if _matches_search(row, arama):
            rows.append(row)
            tb += b
            ta += a
    return rows, [("Yevmiye Satırı", str(len(rows))), ("Toplam Borç", fmt_money(tb)), ("Toplam Alacak", fmt_money(ta))], f"Yevmiye Defteri Satır Bazlı Hareket Dökümü ({d1} - {d2})"


def _rep_yevmiye(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    tb = 0.0
    ta = 0.0
    for f in repo.list_muhasebe_fisleri(firma_id):
        if not _in_date_range(f.get("tarih"), d1, d2):
            continue
        b = _f(f.get("toplam_borc"))
        a = _f(f.get("toplam_alacak"))
        r = [f.get("tarih", ""), str(f.get("fis_no", "")), f.get("fis_turu", ""), f.get("kaynak_modul") or "MUHASEBE", f.get("aciklama") or "-", fmt_money(b), fmt_money(a)]
        if _matches_search(r, arama):
            rows.append(r)
            tb += b
            ta += a
    return rows, [("Fiş Sayısı", str(len(rows))), ("Toplam Borç", fmt_money(tb)), ("Toplam Alacak", fmt_money(ta))], f"Yevmiye Fişleri İcmali ({d1} - {d2})"


def _rep_sinif_analizi(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    sinif_adlari = {
        "1": "1 — Dönen Varlıklar",
        "2": "2 — Duran Varlıklar",
        "3": "3 — Kısa Vadeli Yabancı Kaynaklar",
        "4": "4 — Uzun Vadeli Yabancı Kaynaklar",
        "5": "5 — Özkaynaklar",
        "6": "6 — Gelir Tablosu Hesapları",
        "7": "7 — Maliyet Hesapları (7/A - 7/B)",
    }
    gruplar: dict[str, dict[str, float]] = {}
    for m in repo.get_mizan(firma_id, bas_tarih=d1, bit_tarih=d2, sadece_hareket_gorenler=True):
        if int(m.get("detay", 1)) != 1:
            continue
        s = str(m.get("kod", ""))[:1]
        g = gruplar.setdefault(s, {"adet": 0.0, "borc": 0.0, "alacak": 0.0, "bb": 0.0, "ab": 0.0})
        g["adet"] += 1
        g["borc"] += _f(m.get("borc"))
        g["alacak"] += _f(m.get("alacak"))
        g["bb"] += _f(m.get("borc_bakiye"))
        g["ab"] += _f(m.get("alacak_bakiye"))
    rows = []
    tb = ta = 0.0
    for s in sorted(gruplar.keys()):
        g = gruplar[s]
        row = [sinif_adlari.get(s, f"{s} — Diğer"), str(int(g["adet"])), fmt_money(g["borc"]), fmt_money(g["alacak"]), fmt_money(g["bb"]), fmt_money(g["ab"])]
        if _matches_search(row, arama):
            rows.append(row)
            tb += g["borc"]
            ta += g["alacak"]
    return rows, [("Aktif Sınıf", str(len(rows))), ("Toplam Borç", fmt_money(tb)), ("Toplam Alacak", fmt_money(ta))], f"TDHP Hesap Sınıfları (1xx–7xx) Dağılım Analizi"


def _rep_finansal_oranlar(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    bl = repo.get_bilanco(firma_id)
    gt = repo.get_gelir_tablosu(firma_id, bas_tarih=d1, bit_tarih=d2)
    mizan = repo.get_mizan(firma_id, bas_tarih=d1, bit_tarih=d2, sadece_hareket_gorenler=True)

    def _mizan_net(prefixes: tuple[str, ...]) -> float:
        tot = 0.0
        for m in mizan:
            if "." in str(m.get("kod", "")):
                continue
            if str(m.get("kod", "")).startswith(prefixes):
                tot += _f(m.get("borc_bakiye")) - _f(m.get("alacak_bakiye"))
        return round(tot, 2)

    donen = _f(bl.get("top_donen"))
    duran = _f(bl.get("top_duran"))
    aktif = _f(bl.get("aktif_toplam"))
    kvyk = _f(bl.get("top_kvyk"))
    uvyk = _f(bl.get("top_uvyk"))
    ozkaynak = _f(bl.get("top_ozkaynak"))
    toplam_borc = kvyk + uvyk

    hazir_deger = max(_mizan_net(("100", "101", "102")), 0.0)
    ticari_alacak = max(_mizan_net(("120", "121")), 0.0)
    stoklar = max(_mizan_net(("15",)), 0.0)

    net_satis = _f(gt.get("net_satislar"))
    faaliyet_kari = _f(gt.get("faaliyet_kari"))
    net_kar = _f(gt.get("donem_net_kari"))
    smm = 0.0
    brut_kar = 0.0
    for kalem, tutar, _b in gt.get("satirlar", []):
        if "SATIŞLARIN MALİYETİ" in kalem:
            smm = abs(_f(tutar))
        elif "BRÜT SATIŞ KÂRI" in kalem:
            brut_kar = _f(tutar)

    def _div(a: float, b: float) -> float | None:
        return round(a / b, 2) if abs(b) > 0.005 else None

    cari_oran = _div(donen, kvyk)
    asit_test = _div(donen - stoklar, kvyk)
    nakit_oran = _div(hazir_deger, kvyk)
    nis = round(donen - kvyk, 2)

    kaldirac = _div(toplam_borc * 100.0, aktif)
    ozkaynak_orani = _div(ozkaynak * 100.0, aktif)
    borc_ozkaynak = _div(toplam_borc, ozkaynak)
    kv_borc_agirlik = _div(kvyk * 100.0, _f(bl.get("pasif_toplam")))

    alacak_devir = _div(net_satis, ticari_alacak)
    tahsil_gun = _div(365.0, alacak_devir) if alacak_devir else None
    stok_devir = _div(smm, stoklar)
    stok_gun = _div(365.0, stok_devir) if stok_devir else None
    aktif_devir = _div(net_satis, aktif)

    brut_marj = _div(brut_kar * 100.0, net_satis)
    faaliyet_marj = _div(faaliyet_kari * 100.0, net_satis)
    net_marj = _div(net_kar * 100.0, net_satis)
    roa = _div(net_kar * 100.0, aktif)
    roe = _div(net_kar * 100.0, ozkaynak)

    def _fmt_ratio(v: float | None, suffix: str = "") -> str:
        return f"{v:.2f}{suffix}" if v is not None else "Hesaplanamadı (0)"

    def _yorum_ge(v: float | None, iyi: float, orta: float) -> str:
        if v is None:
            return "Veri Yetersiz"
        if v >= iyi:
            return "✅ Güçlü / İdeal"
        if v >= orta:
            return "⚠️ İzlenmeli"
        return "⛔ Zayıf / Riskli"

    def _yorum_le(v: float | None, iyi: float, orta: float) -> str:
        if v is None:
            return "Veri Yetersiz"
        if v <= iyi:
            return "✅ Sağlıklı"
        if v <= orta:
            return "⚠️ Orta Risk"
        return "⛔ Yüksek Borç Yükü"

    rows = [
        ["1. Likidite", "Cari Oran", "Dönen Varlıklar / KVYK", _fmt_ratio(cari_oran, "x"), "1.50x – 2.00x", _yorum_ge(cari_oran, 1.5, 1.0)],
        ["1. Likidite", "Asit-Test (Likidite) Oranı", "(Dönen Varlıklar - Stoklar) / KVYK", _fmt_ratio(asit_test, "x"), ">= 1.00x", _yorum_ge(asit_test, 1.0, 0.7)],
        ["1. Likidite", "Nakit (Disponibilite) Oranı", "Hazır Değerler / KVYK", _fmt_ratio(nakit_oran, "x"), ">= 0.20x", _yorum_ge(nakit_oran, 0.2, 0.1)],
        ["1. Likidite", "Net İşletme Sermayesi", "Dönen Varlıklar − KVYK", f"{fmt_money(nis)} TL", "> 0 TL", "✅ Pozitif" if nis > 0 else "⛔ Negatif"],
        ["2. Mali Yapı", "Finansal Kaldıraç Oranı", "(KVYK + UVYK) / Aktif Toplamı", _fmt_ratio(kaldirac, "%"), "<= %50", _yorum_le(kaldirac, 50.0, 70.0)],
        ["2. Mali Yapı", "Özkaynak Oranı", "Özkaynaklar / Aktif Toplamı", _fmt_ratio(ozkaynak_orani, "%"), ">= %40", _yorum_ge(ozkaynak_orani, 40.0, 25.0)],
        ["2. Mali Yapı", "Borç / Özkaynak Oranı", "Toplam Yabancı Kaynak / Özkaynak", _fmt_ratio(borc_ozkaynak, "x"), "<= 1.00x", _yorum_le(borc_ozkaynak, 1.0, 2.0)],
        ["2. Mali Yapı", "Kısa Vadeli Borç Ağırlığı", "KVYK / Pasif Toplamı", _fmt_ratio(kv_borc_agirlik, "%"), "<= %40", _yorum_le(kv_borc_agirlik, 40.0, 60.0)],
        ["3. Faaliyet", "Ticari Alacak Devir Hızı", "Net Satışlar / Ticari Alacaklar", _fmt_ratio(alacak_devir, " devir"), "Yüksek Olmalı", _yorum_ge(alacak_devir, 6.0, 3.0)],
        ["3. Faaliyet", "Ortalama Tahsilat Süresi", "365 / Alacak Devir Hızı", _fmt_ratio(tahsil_gun, " gün"), "<= 60 gün", _yorum_le(tahsil_gun, 60.0, 90.0)],
        ["3. Faaliyet", "Stok Devir Hızı", "SMM / Stoklar", _fmt_ratio(stok_devir, " devir"), "Yüksek Olmalı", _yorum_ge(stok_devir, 4.0, 2.0)],
        ["3. Faaliyet", "Stokta Kalma Süresi", "365 / Stok Devir Hızı", _fmt_ratio(stok_gun, " gün"), "<= 90 gün", _yorum_le(stok_gun, 90.0, 150.0)],
        ["3. Faaliyet", "Aktif Devir Hızı", "Net Satışlar / Aktif Toplamı", _fmt_ratio(aktif_devir, "x"), ">= 1.00x", _yorum_ge(aktif_devir, 1.0, 0.5)],
        ["4. Kârlılık", "Brüt Satış Kâr Marjı", "Brüt Satış Kârı / Net Satışlar", _fmt_ratio(brut_marj, "%"), ">= %20", _yorum_ge(brut_marj, 20.0, 10.0)],
        ["4. Kârlılık", "Faaliyet Kâr Marjı", "Faaliyet Kârı / Net Satışlar", _fmt_ratio(faaliyet_marj, "%"), ">= %10", _yorum_ge(faaliyet_marj, 10.0, 3.0)],
        ["4. Kârlılık", "Net Kâr Marjı", "Dönem Net Kârı / Net Satışlar", _fmt_ratio(net_marj, "%"), ">= %8", _yorum_ge(net_marj, 8.0, 2.0)],
        ["4. Kârlılık", "Aktif Kârlılığı (ROA)", "Dönem Net Kârı / Aktif Toplamı", _fmt_ratio(roa, "%"), ">= %5", _yorum_ge(roa, 5.0, 1.0)],
        ["4. Kârlılık", "Özkaynak Kârlılığı (ROE)", "Dönem Net Kârı / Özkaynaklar", _fmt_ratio(roe, "%"), ">= %15", _yorum_ge(roe, 15.0, 5.0)],
    ]
    rows = [r for r in rows if _matches_search(r, arama)]
    return (
        rows,
        [
            ("Cari Oran", _fmt_ratio(cari_oran, "x")),
            ("Net Kâr Marjı", _fmt_ratio(net_marj, "%")),
            ("Finansal Kaldıraç", _fmt_ratio(kaldirac, "%")),
        ],
        f"Finansal Tablolar Rasyo / Oran Analizi • Net İşletme Sermayesi: {fmt_money(nis)} TL",
    )


def _rep_dikey_bilanco(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    bl = repo.get_bilanco(firma_id)
    aktif_t = _f(bl.get("aktif_toplam")) or 1.0
    pasif_t = _f(bl.get("pasif_toplam")) or 1.0
    rows = []

    def _append_group(bolum: str, items: list[tuple[str, float]], grup_top: float, genel_top: float):
        gt = grup_top if abs(grup_top) > 0.005 else 1.0
        rows.append([bolum, f"TOPLAM {bolum}", fmt_money(grup_top), "%100,00", f"%{(grup_top / genel_top) * 100.0:.2f}"])
        for ad, tut in items:
            rows.append([bolum, f"  {ad}", fmt_money(tut), f"%{(tut / gt) * 100.0:.2f}", f"%{(tut / genel_top) * 100.0:.2f}"])

    _append_group("AKTİF — Dönen Varlıklar", bl.get("donen", []), _f(bl.get("top_donen")), aktif_t)
    _append_group("AKTİF — Duran Varlıklar", bl.get("duran", []), _f(bl.get("top_duran")), aktif_t)
    _append_group("PASİF — Kısa Vadeli Yabancı Kaynaklar", bl.get("kvyk", []), _f(bl.get("top_kvyk")), pasif_t)
    _append_group("PASİF — Uzun Vadeli Yabancı Kaynaklar", bl.get("uvyk", []), _f(bl.get("top_uvyk")), pasif_t)
    _append_group("PASİF — Özkaynaklar", bl.get("ozkaynak", []), _f(bl.get("top_ozkaynak")), pasif_t)

    rows = [r for r in rows if _matches_search(r, arama)]
    return (
        rows,
        [
            ("Dönen Varlık Payı", f"%{(_f(bl.get('top_donen')) / aktif_t) * 100.0:.1f}"),
            ("Duran Varlık Payı", f"%{(_f(bl.get('top_duran')) / aktif_t) * 100.0:.1f}"),
            ("Özkaynak Payı", f"%{(_f(bl.get('top_ozkaynak')) / pasif_t) * 100.0:.1f}"),
        ],
        "Bilanço Dikey Yüzde Analizi (Aktif & Pasif = %100)",
    )


def _rep_dikey_gelir_tablosu(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    gt = repo.get_gelir_tablosu(firma_id, bas_tarih=d1, bit_tarih=d2)
    net_satis = _f(gt.get("net_satislar"))
    baz = net_satis if abs(net_satis) > 0.005 else (_f(gt.get("brut_satislar")) or 1.0)
    rows = []
    for kalem, tutar, is_bold in gt.get("satirlar", []):
        oran = (_f(tutar) / baz) * 100.0
        row = [kalem, "ANA KALEM" if is_bold else "Detay", fmt_money(_f(tutar)), f"%{oran:.2f}"]
        if _matches_search(row, arama):
            rows.append(row)
    return (
        rows,
        [
            ("Net Satışlar (Baz=%100)", fmt_money(net_satis)),
            ("Faaliyet Kârı", fmt_money(_f(gt.get("faaliyet_kari")))),
            ("Dönem Net Kârı", fmt_money(_f(gt.get("donem_net_kari")))),
        ],
        f"Gelir Tablosu Dikey Analizi ({d1} - {d2})",
    )


def _rep_yatay_trend(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    sql = """
        SELECT substr(f.tarih, 1, 7) AS ay,
               s.hesap_kodu,
               SUM(s.borc) AS borc,
               SUM(s.alacak) AS alacak
        FROM muhasebe_fis_satirlari s
        JOIN muhasebe_fisleri f ON f.id = s.fis_id
        WHERE f.firma_id = ? AND f.tarih >= ? AND f.tarih <= ?
          AND (s.hesap_kodu LIKE '6%' OR s.hesap_kodu LIKE '7%')
        GROUP BY ay, s.hesap_kodu
        ORDER BY ay ASC
    """
    aylar: dict[str, dict[str, float]] = {}
    for r in repo.conn.execute(sql, (firma_id, d1, d2)).fetchall():
        ay = r["ay"] or "Bilinmeyen"
        kod = str(r["hesap_kodu"] or "")
        d = aylar.setdefault(ay, {"gelir": 0.0, "maliyet_gider": 0.0})
        b = _f(r["borc"])
        a = _f(r["alacak"])
        if kod.startswith(("60", "64", "67")):
            d["gelir"] += max(0.0, a - b)
        elif kod.startswith(("61", "62", "63", "65", "66", "68", "7")):
            d["maliyet_gider"] += max(0.0, b - a)

    rows = []
    onceki_kar: float | None = None
    top_gel = top_gid = 0.0
    for ay in sorted(aylar.keys()):
        d = aylar[ay]
        kar = d["gelir"] - d["maliyet_gider"]
        if onceki_kar is None:
            deg_tl = "-"
            deg_pct = "Baz Ay"
        else:
            fark = kar - onceki_kar
            deg_tl = fmt_money(fark)
            deg_pct = f"%{(fark / abs(onceki_kar)) * 100.0:.1f}" if abs(onceki_kar) > 0.005 else "-"
        onceki_kar = kar
        row = [ay, fmt_money(d["gelir"]), fmt_money(d["maliyet_gider"]), fmt_money(kar), deg_tl, deg_pct]
        if _matches_search(row, arama):
            rows.append(row)
            top_gel += d["gelir"]
            top_gid += d["maliyet_gider"]
    return (
        rows,
        [("Dönem Geliri", fmt_money(top_gel)), ("Maliyet & Gider", fmt_money(top_gid)), ("Kümülatif Kâr/Zarar", fmt_money(top_gel - top_gid))],
        f"Aylık Yatay Trend Analizi ({len(rows)} ay)",
    )


def _mizan_hesap_map(repo: Repository, firma_id: int, d1: str, d2: str) -> dict[str, dict[str, float]]:
    res: dict[str, dict[str, float]] = {}
    for m in repo.get_mizan(firma_id, bas_tarih=d1, bit_tarih=d2, sadece_hareket_gorenler=True):
        kod = str(m.get("kod", ""))
        if "." in kod:
            continue
        res[kod] = {
            "borc": _f(m.get("borc")),
            "alacak": _f(m.get("alacak")),
            "bb": _f(m.get("borc_bakiye")),
            "ab": _f(m.get("alacak_bakiye")),
            "net_borc": round(_f(m.get("borc_bakiye")) - _f(m.get("alacak_bakiye")), 2),
            "net_alacak": round(_f(m.get("alacak_bakiye")) - _f(m.get("borc_bakiye")), 2),
        }
    return res


def _rep_satislarin_maliyeti_tablosu(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    mm = _mizan_hesap_map(repo, firma_id, d1, d2)
    nb = lambda k: max(0.0, mm.get(k, {}).get("net_borc", 0.0))

    ilk_madde = nb("710")
    direkt_iscilik = nb("720")
    genel_uretim = nb("730")
    top_uretim = round(ilk_madde + direkt_iscilik + genel_uretim, 2)
    yari_mamul_stok = nb("151")
    mamul_stok = nb("152")
    uretilen_mamul_maliyeti = max(0.0, top_uretim - yari_mamul_stok)
    smm_mamul = nb("620") or max(0.0, uretilen_mamul_maliyeti - mamul_stok)

    ticari_mal_stok = nb("153")
    satilan_ticari_mal = nb("621")
    satilan_hizmet = nb("622") or nb("740")
    diger_satis_mal = nb("623")
    toplam_smm = round(smm_mamul + satilan_ticari_mal + satilan_hizmet + diger_satis_mal, 2)

    rows = [
        ["I. ÜRETİM MALİYETİ", "A. Direkt İlk Madde ve Malzeme Giderleri (710)", fmt_money(ilk_madde)],
        ["I. ÜRETİM MALİYETİ", "B. Direkt İşçilik Giderleri (720)", fmt_money(direkt_iscilik)],
        ["I. ÜRETİM MALİYETİ", "C. Genel Üretim Giderleri (730)", fmt_money(genel_uretim)],
        ["I. ÜRETİM MALİYETİ", "TOPLAM ÜRETİM MALİYETİ", fmt_money(top_uretim)],
        ["I. ÜRETİM MALİYETİ", "Yarı Mamul Stokları (151)", fmt_money(yari_mamul_stok)],
        ["I. ÜRETİM MALİYETİ", "ÜRETİLEN MAMUL MALİYETİ", fmt_money(uretilen_mamul_maliyeti)],
        ["I. ÜRETİM MALİYETİ", "Dönem Sonu Mamul Stokları (152)", fmt_money(mamul_stok)],
        ["I. ÜRETİM MALİYETİ", "1. Satılan Mamul Maliyeti (620)", fmt_money(smm_mamul)],
        ["II. TİCARİ FAALİYET", "Dönem Sonu Ticari Mallar Stoku (153)", fmt_money(ticari_mal_stok)],
        ["II. TİCARİ FAALİYET", "2. Satılan Ticari Mallar Maliyeti (621)", fmt_money(satilan_ticari_mal)],
        ["III. HİZMET & DİĞER", "3. Satılan Hizmet Maliyeti (622 / 740)", fmt_money(satilan_hizmet)],
        ["III. HİZMET & DİĞER", "4. Diğer Satışların Maliyeti (623)", fmt_money(diger_satis_mal)],
        ["GENEL TOPLAM", "SATIŞLARIN MALİYETİ TOPLAMI", fmt_money(toplam_smm)],
    ]
    rows = [r for r in rows if _matches_search(r, arama)]
    return rows, [("Toplam Üretim Maliyeti", fmt_money(top_uretim)), ("Ticari Mal Maliyeti", fmt_money(satilan_ticari_mal)), ("Toplam SMM", fmt_money(toplam_smm))], f"TDHP Satışların Maliyeti Tablosu ({d1} - {d2})"


def _rep_nakit_akim_tablosu(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    mm = _mizan_hesap_map(repo, firma_id, d1, d2)
    gt = repo.get_gelir_tablosu(firma_id, bas_tarih=d1, bit_tarih=d2)
    net_kar = _f(gt.get("donem_net_kari"))
    amortisman = max(0.0, mm.get("257", {}).get("net_alacak", 0.0))

    alacak_degisim = -(mm.get("120", {}).get("net_borc", 0.0) + mm.get("121", {}).get("net_borc", 0.0))
    stok_degisim = -(mm.get("150", {}).get("net_borc", 0.0) + mm.get("153", {}).get("net_borc", 0.0))
    borc_degisim = mm.get("320", {}).get("net_alacak", 0.0) + mm.get("321", {}).get("net_alacak", 0.0)
    isletme_nakit = round(net_kar + amortisman + alacak_degisim + stok_degisim + borc_degisim, 2)

    duran_varlik_cikis = -(
        max(0.0, mm.get("252", {}).get("net_borc", 0.0))
        + max(0.0, mm.get("253", {}).get("net_borc", 0.0))
        + max(0.0, mm.get("254", {}).get("net_borc", 0.0))
        + max(0.0, mm.get("255", {}).get("net_borc", 0.0))
    )
    yatirim_nakit = round(duran_varlik_cikis, 2)

    kredi_artisi = mm.get("300", {}).get("net_alacak", 0.0) + mm.get("400", {}).get("net_alacak", 0.0)
    sermaye_artisi = mm.get("500", {}).get("net_alacak", 0.0)
    finansman_nakit = round(kredi_artisi + sermaye_artisi, 2)

    net_degisim = round(isletme_nakit + yatirim_nakit + finansman_nakit, 2)
    donem_sonu_nakit = round(
        mm.get("100", {}).get("net_borc", 0.0) + mm.get("102", {}).get("net_borc", 0.0) + mm.get("101", {}).get("net_borc", 0.0),
        2,
    )

    rows = [
        ["I. İŞLETME FAALİYETLERİ", "Dönem Net Kârı / Zararı", fmt_money(net_kar)],
        ["I. İŞLETME FAALİYETLERİ", "(+) Amortisman ve Tükenme Payları (257)", fmt_money(amortisman)],
        ["I. İŞLETME FAALİYETLERİ", "Ticari Alacaklardaki Değişim (120/121)", fmt_money(alacak_degisim)],
        ["I. İŞLETME FAALİYETLERİ", "Stoklardaki Değişim (150/153)", fmt_money(stok_degisim)],
        ["I. İŞLETME FAALİYETLERİ", "Ticari Borçlardaki Değişim (320/321)", fmt_money(borc_degisim)],
        ["I. İŞLETME FAALİYETLERİ", "İşletme Faaliyetlerinden Net Nakit Akışı", fmt_money(isletme_nakit)],
        ["II. YATIRIM FAALİYETLERİ", "Maddi Duran Varlık Alımları (252–255)", fmt_money(duran_varlik_cikis)],
        ["II. YATIRIM FAALİYETLERİ", "Yatırım Faaliyetlerinden Net Nakit Akışı", fmt_money(yatirim_nakit)],
        ["III. FİNANSMAN FAALİYETLERİ", "Banka Kredileri Değişimi (300/400)", fmt_money(kredi_artisi)],
        ["III. FİNANSMAN FAALİYETLERİ", "Sermaye Artırımı (500)", fmt_money(sermaye_artisi)],
        ["III. FİNANSMAN FAALİYETLERİ", "Finansman Faaliyetlerinden Net Nakit Akışı", fmt_money(finansman_nakit)],
        ["ÖZET", "Dönem Net Nakit Artışı / Azalışı", fmt_money(net_degisim)],
        ["ÖZET", "Dönem Sonu Hazır Değerler (100+101+102)", fmt_money(donem_sonu_nakit)],
    ]
    rows = [r for r in rows if _matches_search(r, arama)]
    return rows, [("İşletme Nakit Akışı", fmt_money(isletme_nakit)), ("Yatırım & Finansman", fmt_money(yatirim_nakit + finansman_nakit)), ("Dönem Sonu Nakit", fmt_money(donem_sonu_nakit))], f"TDHP Nakit Akım Tablosu ({d1} - {d2})"


def _rep_fon_akim_tablosu(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    bl = repo.get_bilanco(firma_id)
    gt = repo.get_gelir_tablosu(firma_id, bas_tarih=d1, bit_tarih=d2)
    net_kar = max(0.0, _f(gt.get("donem_net_kari")))
    net_zarar = abs(min(0.0, _f(gt.get("donem_net_kari"))))
    kvyk_artis = _f(bl.get("top_kvyk"))
    uvyk_artis = _f(bl.get("top_uvyk"))
    ozkaynak_taban = max(0.0, _f(bl.get("top_ozkaynak")) - net_kar + net_zarar)

    donen_kullanim = _f(bl.get("top_donen"))
    duran_kullanim = _f(bl.get("top_duran"))
    top_kaynak = round(net_kar + kvyk_artis + uvyk_artis + ozkaynak_taban, 2)
    top_kullanim = round(net_zarar + donen_kullanim + duran_kullanim, 2)

    rows = [
        ["KAYNAKLAR", "1. Olağan Faaliyetlerden Sağlanan Kaynaklar (Net Kâr)", fmt_money(net_kar)],
        ["KAYNAKLAR", "2. Kısa Vadeli Yabancı Kaynak Artışları (3xx)", fmt_money(kvyk_artis)],
        ["KAYNAKLAR", "3. Uzun Vadeli Yabancı Kaynak Artışları (4xx)", fmt_money(uvyk_artis)],
        ["KAYNAKLAR", "4. Sermaye ve Yedekler Kaynağı (5xx)", fmt_money(ozkaynak_taban)],
        ["KAYNAKLAR", "TOPLAM FON KAYNAKLARI", fmt_money(top_kaynak)],
        ["KULLANIMLAR", "1. Faaliyet Zararı Nedeniyle Fon Çıkışı", fmt_money(net_zarar)],
        ["KULLANIMLAR", "2. Dönen Varlık Yatırımları (1xx)", fmt_money(donen_kullanim)],
        ["KULLANIMLAR", "3. Duran Varlık Yatırımları (2xx)", fmt_money(duran_kullanim)],
        ["KULLANIMLAR", "TOPLAM FON KULLANIMLARI", fmt_money(top_kullanim)],
    ]
    rows = [r for r in rows if _matches_search(r, arama)]
    return rows, [("Toplam Kaynaklar", fmt_money(top_kaynak)), ("Toplam Kullanımlar", fmt_money(top_kullanim)), ("Fark", fmt_money(top_kaynak - top_kullanim))], "TDHP Fon Akım Tablosu (Kaynaklar & Kullanımlar)"


def _rep_ozkaynak_degisim_tablosu(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    mm = _mizan_hesap_map(repo, firma_id, d1, d2)
    gt = repo.get_gelir_tablosu(firma_id, bas_tarih=d1, bit_tarih=d2)
    acilis_sql = """
        SELECT s.hesap_kodu, SUM(s.alacak - s.borc) AS acilis
        FROM muhasebe_fis_satirlari s
        JOIN muhasebe_fisleri f ON f.id = s.fis_id
        WHERE f.firma_id = ? AND f.fis_turu = 'ACILIS' AND s.hesap_kodu LIKE '5%'
        GROUP BY s.hesap_kodu
    """
    acilis_map = {str(r["hesap_kodu"])[:3]: _f(r["acilis"]) for r in repo.conn.execute(acilis_sql, (firma_id,)).fetchall()}

    kalemler = [
        ("500", "Ödenmiş Sermaye"),
        ("520", "Hisse Senedi İhraç Primleri / Sermaye Yedekleri"),
        ("540", "Yasal Yedekler"),
        ("542", "Olağanüstü Yedekler"),
        ("570", "Geçmiş Yıllar Kârları"),
        ("580", "Geçmiş Yıllar Zararları (-)"),
        ("590", "Dönem Net Kârı"),
        ("591", "Dönem Net Zararı (-)"),
    ]
    rows = []
    top_bas = top_deg = top_son = 0.0
    for kod, ad in kalemler:
        donem_basi = round(acilis_map.get(kod, 0.0), 2)
        if kod in ("590", "591") and kod not in mm:
            nk = _f(gt.get("donem_net_kari"))
            donem_sonu = nk if (kod == "590" and nk > 0) else (nk if (kod == "591" and nk < 0) else 0.0)
        else:
            donem_sonu = round(mm.get(kod, {}).get("net_alacak", 0.0), 2)
        degisim = round(donem_sonu - donem_basi, 2)
        if donem_basi == 0 and donem_sonu == 0 and kod not in ("500", "590"):
            continue
        row = [kod, ad, fmt_money(donem_basi), fmt_money(degisim), fmt_money(donem_sonu)]
        if _matches_search(row, arama):
            rows.append(row)
            top_bas += donem_basi
            top_deg += degisim
            top_son += donem_sonu
    return rows, [("Dönem Başı Özkaynak", fmt_money(top_bas)), ("Dönem İçi Değişim", fmt_money(top_deg)), ("Dönem Sonu Özkaynak", fmt_money(top_son))], "TDHP Özkaynaklar Değişim Tablosu"


def _rep_nis_degisim_tablosu(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    bl = repo.get_bilanco(firma_id)
    donen = _f(bl.get("top_donen"))
    kvyk = _f(bl.get("top_kvyk"))
    nis = round(donen - kvyk, 2)
    rows = []
    for ad, tut in bl.get("donen", []):
        rows.append(["Dönen Varlıklar (+)", ad, fmt_money(tut)])
    rows.append(["ARA TOPLAM", "DÖNEN VARLIKLAR TOPLAMI", fmt_money(donen)])
    for ad, tut in bl.get("kvyk", []):
        rows.append(["Kısa Vadeli Yabancı Kaynaklar (-)", ad, fmt_money(-tut)])
    rows.append(["ARA TOPLAM", "KISA VADELİ YABANCI KAYNAKLAR TOPLAMI (-)", fmt_money(-kvyk)])
    rows.append(["SONUÇ", "NET İŞLETME SERMAYESİ (Dönen Varlıklar − KVYK)", fmt_money(nis)])
    rows = [r for r in rows if _matches_search(r, arama)]
    return rows, [("Dönen Varlıklar", fmt_money(donen)), ("KVYK", fmt_money(kvyk)), ("Net İşletme Sermayesi", fmt_money(nis))], "Net İşletme Sermayesi (NİS) Analiz Tablosu"


def _rep_kar_dagitim_tablosu(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    gt = repo.get_gelir_tablosu(firma_id, bas_tarih=d1, bit_tarih=d2)
    mm = _mizan_hesap_map(repo, firma_id, d1, d2)
    donem_kari = _f(gt.get("donem_kari"))
    vergi_karsiligi = max(0.0, donem_kari - _f(gt.get("donem_net_kari")))
    net_kar = _f(gt.get("donem_net_kari"))
    gecmis_zarar = max(0.0, mm.get("580", {}).get("net_borc", 0.0))
    dagitilabilir_kar = max(0.0, round(net_kar - gecmis_zarar, 2))
    yedek_1 = round(dagitilabilir_kar * 0.05, 2) if dagitilabilir_kar > 0 else 0.0
    sermaye = max(0.0, mm.get("500", {}).get("net_alacak", 0.0))
    temettu_1 = min(round(sermaye * 0.05, 2), max(0.0, dagitilabilir_kar - yedek_1)) if dagitilabilir_kar > 0 else 0.0
    olaganustu_yedek = max(0.0, round(dagitilabilir_kar - yedek_1 - temettu_1, 2))

    rows = [
        ["A. DÖNEM KÂRI", "Ticari Bilanço Kârı (690)", fmt_money(donem_kari)],
        ["A. DÖNEM KÂRI", "Ödenecek Vergi ve Yasal Yükümlülükler (-) (691)", fmt_money(-vergi_karsiligi)],
        ["B. NET KÂR", "DÖNEM NET KÂRI (692 / 590)", fmt_money(net_kar)],
        ["B. NET KÂR", "Geçmiş Yıllar Zararları (-) (580)", fmt_money(-gecmis_zarar)],
        ["B. NET KÂR", "Dağıtılabilir Dönem Net Kârı", fmt_money(dagitilabilir_kar)],
        ["C. KÂR DAĞITIMI", "I. Tertip Yasal Yedek Akçe (%5 TTK Md. 519)", fmt_money(yedek_1)],
        ["C. KÂR DAĞITIMI", "Ortaklara I. Temettü (Ödenmiş Sermayenin %5'i)", fmt_money(temettu_1)],
        ["C. KÂR DAĞITIMI", "Olağanüstü Yedekler / Dağıtılmayan Kâr (542/570)", fmt_money(olaganustu_yedek)],
    ]
    rows = [r for r in rows if _matches_search(r, arama)]
    return rows, [("Dönem Net Kârı", fmt_money(net_kar)), ("I. Tertip Yedek (%5)", fmt_money(yedek_1)), ("Dağıtılmayan / Yedek", fmt_money(olaganustu_yedek))], "TTK & TDHP Kâr Dağıtım Tablosu"


def _rep_personel(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    brut = 0.0
    for p in repo.list_personeller(firma_id):
        b = _f(p.get("brut_ucret"))
        r = [p.get("sicil_no", ""), p.get("ad_soyad", ""), p.get("departman") or "-", p.get("gorev") or "-", p.get("ise_giris_tarihi") or "-", fmt_money(b), p.get("durum", "AKTIF")]
        if _matches_search(r, arama):
            rows.append(r)
            brut += b
    return rows, [("Personel Sayısı", str(len(rows))), ("Aylık Brüt Toplam", fmt_money(brut)), ("Ortalama Brüt", fmt_money(brut / len(rows) if rows else 0.0))], f"Toplam {len(rows)} personel"


def _rep_bordrolar(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    net_top = 0.0
    brut_top = 0.0
    for b in repo.list_bordrolar(firma_id):
        br = _f(b.get("brut_ucret"))
        nt = _f(b.get("net_odenecek") or b.get("net_ucret"))
        r = [f"{b.get('donem_yil', '')}/{int(b.get('donem_ay', 0) or 0):02d}", b.get("ad_soyad") or "-", str(b.get("calisma_gun", 30)), fmt_money(br), fmt_money(_f(b.get("sgk_isci"))), fmt_money(_f(b.get("gelir_vergisi"))), fmt_money(nt)]
        if _matches_search(r, arama):
            rows.append(r)
            brut_top += br
            net_top += nt
    return rows, [("Bordro Kaydı", str(len(rows))), ("Brüt Toplam", fmt_money(brut_top)), ("Net Ödenecek", fmt_money(net_top))], f"Toplam Net Ödeme: {fmt_money(net_top)}"


def _rep_demirbas(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    maliyet = 0.0
    birikmis = 0.0
    for d in repo.list_demirbaslar(firma_id):
        al = _f(d.get("alis_tutari"))
        ba = _f(d.get("birikmis_amortisman"))
        net = al - ba
        r = [d.get("kod", ""), d.get("ad", ""), d.get("alis_tarihi", ""), f"%{d.get('amortisman_orani', 20)}", fmt_money(al), fmt_money(ba), fmt_money(net)]
        if _matches_search(r, arama):
            rows.append(r)
            maliyet += al
            birikmis += ba
    return rows, [("Demirbaş Adedi", str(len(rows))), ("Maliyet Toplamı", fmt_money(maliyet)), ("Net Aktif Değer", fmt_money(maliyet - birikmis))], f"Birikmiş Amortisman: {fmt_money(birikmis)}"


def _rep_kira(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    brut = 0.0
    stopaj = 0.0
    for k in repo.list_kira_tahakkuklari(firma_id):
        br = _f(k.get("brut_kira"))
        st = _f(k.get("stopaj_tutari"))
        nt = _f(k.get("net_kira"))
        r = [k.get("donem", ""), k.get("gayrimenkul_adi") or "-", k.get("mal_sahibi") or "-", fmt_money(br), fmt_money(st), fmt_money(nt), k.get("durum", "TAHAKKUK")]
        if _matches_search(r, arama):
            rows.append(r)
            brut += br
            stopaj += st
    return rows, [("Tahakkuk Sayısı", str(len(rows))), ("Brüt Kira", fmt_money(brut)), ("Muhtasar Stopaj", fmt_money(stopaj))], f"Net Ödenecek Kira: {fmt_money(brut - stopaj)}"


def _rep_smm(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    top_net = 0.0
    for m in repo.list_serbest_meslek_makbuzlari(firma_id):
        if not _in_date_range(m.get("tarih"), d1, d2):
            continue
        r = [m.get("tarih", ""), m.get("makbuz_no", ""), m.get("musteri_unvan") or "-", fmt_money(_f(m.get("brut_ucret"))), fmt_money(_f(m.get("stopaj_tutari"))), fmt_money(_f(m.get("kdv_tutari"))), fmt_money(_f(m.get("net_tahsilat")))]
        if _matches_search(r, arama):
            rows.append(r)
            top_net += _f(m.get("net_tahsilat"))
    return rows, [("Makbuz Sayısı", str(len(rows))), ("Net Tahsilat", fmt_money(top_net)), ("Dönem", f"{d1}..{d2}")], f"Toplam Net Tahsilat: {fmt_money(top_net)}"


def _rep_gib_ebelge(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    rows = []
    top = 0.0
    for e in repo.list_gib_ebelgeler(firma_id):
        if not _in_date_range(e.get("tarih"), d1, d2):
            continue
        r = [e.get("tarih", ""), e.get("belge_no", ""), e.get("belge_turu", ""), e.get("alici_unvan") or "-", e.get("durum", ""), fmt_money(_f(e.get("genel_toplam")))]
        if _matches_search(r, arama):
            rows.append(r)
            top += _f(e.get("genel_toplam"))
    return rows, [("e-Belge Sayısı", str(len(rows))), ("Toplam Tutar", fmt_money(top)), ("Dönem", f"{d1}..{d2}")], f"GİB e-Belge Dökümü: {len(rows)} belge"


def _rep_beyannameler(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    faturalar = [f for f in repo.list_faturalar(firma_id) if _in_date_range(f.get("tarih"), d1, d2)]
    h_kdv = sum(_f(f.get("kdv_toplam")) for f in faturalar if "SATIS" in str(f.get("tur", "")).upper())
    i_kdv = sum(_f(f.get("kdv_toplam")) for f in faturalar if "ALIS" in str(f.get("tur", "")).upper())
    bordrolar = repo.list_bordrolar(firma_id)
    gv_stopaj = sum(_f(b.get("gelir_vergisi")) for b in bordrolar) + sum(_f(k.get("stopaj_tutari")) for k in repo.list_kira_tahakkuklari(firma_id))
    sgk_prim = sum(_f(b.get("sgk_isci")) + _f(b.get("sgk_isveren")) for b in bordrolar)
    rows = [
        ["KDV-1 Beyannamesi", "Aylık (Ayın 28'i)", fmt_money(max(h_kdv - i_kdv, 0.0)), "Hesaplanan - İndirilecek"],
        ["MUHSGK (Muhtasar & SGK)", "Aylık (Ayın 26'sı)", fmt_money(gv_stopaj + sgk_prim), "Ücret + Kira Stopajı + SGK"],
        ["Geçici Vergi (GGECICI/KGECICI)", "3 Aylık", fmt_money(0.0), "Gelir Tablosu Bazlı"],
        ["Form Ba / Bs Mutabakat", "Aylık (Ay Sonu)", str(len(faturalar)) + " Fatura", "5.000 TL Üstü Kontrol"],
    ]
    rows = [r for r in rows if _matches_search(r, arama)]
    return rows, [("Tahmini KDV", fmt_money(max(h_kdv - i_kdv, 0.0))), ("Stopaj + SGK", fmt_money(gv_stopaj + sgk_prim)), ("Beyanname Türü", str(len(rows)))], "Beyanname & Vergi Takvimi Özeti"


def _rep_firma_bilgileri(repo: Repository, firma_id: int, d1: str, d2: str, arama: str):
    subeler = repo.list_firma_subeler(firma_id)
    ortaklar = repo.list_firma_ortaklar(firma_id)
    belgeler = repo.list_firma_belgeler(firma_id)
    donemler = repo.list_firma_donemleri(firma_id)
    rows = []
    for s in subeler:
        rows.append(["Şube / İşyeri", s.get("sube_kodu", ""), s.get("sube_adi", ""), f"{s.get('vergi_dairesi', '-')} / SGK: {s.get('sgk_sicil_no', '-')}"])
    for o in ortaklar:
        rows.append(["Ortak / Yönetici", o.get("tc_vkn", ""), o.get("ad_soyad", ""), f"Hisse: %{o.get('hisse_orani', 0):.2f} • {o.get('gorev', '')}"])
    for b in belgeler:
        rows.append(["Resmi Evrak / Sertifika", b.get("belge_no", "-"), b.get("belge_turu", ""), f"Bitiş: {b.get('gecerlilik_bitis') or 'Süresiz'}"])
    for d in donemler:
        rows.append(["Mali Dönem", str(d.get("yil", "")), d.get("defter_turu", ""), "Kilitli" if d.get("kilitli") else "Açık"])
    rows = [r for r in rows if _matches_search(r, arama)]
    return rows, [("Şube", str(len(subeler))), ("Ortak", str(len(ortaklar))), ("Resmi Evrak", str(len(belgeler)))], f"Toplam {len(rows)} kurumsal kayıt"


# ---------------------------------------------------------------------------
# Rapor Kataloğu
# ---------------------------------------------------------------------------

MODULE_REPORT_DEFS: dict[str, dict[str, Any]] = {
    "genel": {
        "title": "⭐ Yönetici Özeti & Konsolide Raporlar",
        "reports": [
            {
                "id": "yonetici_ozeti",
                "title": "Konsolide Finansal Yönetici Özeti",
                "desc": "Kasa, banka, cari alacak/borç, stok değeri, ciro, çek/senet, personel ve demirbaş özetini tek tabloda sunar.",
                "headers": ["Finansal Kalem", "Kapsam / Adet", "Tutar (TL)", "Açıklama"],
                "num_cols": [2],
                "builder": _rep_genel_yonetici,
            },
            {
                "id": "kdv_pozisyon",
                "title": "Dönem KDV Pozisyon Analizi",
                "desc": "Satış faturalarından hesaplanan KDV ile alış faturalarından indirilecek KDV karşılaştırması.",
                "headers": ["KDV Kalemi", "Belge Sayısı", "Tutar (TL)"],
                "num_cols": [1, 2],
                "builder": _rep_genel_kdv_ozet,
            },
        ],
    },
    "cari": {
        "title": "CRİ — Cari Hesaplar Raporları",
        "reports": [
            {
                "id": "cari_bakiye",
                "title": "Cari Bakiye & Borç/Alacak Listesi",
                "desc": "Tüm cari hesapların borç, alacak ve net bakiye durumunu listeler.",
                "headers": ["Cari Kodu", "Ünvan", "Tip", "VKN / TCKN", "Borç", "Alacak", "Bakiye", "Durum"],
                "num_cols": [4, 5, 6],
                "builder": _rep_cari_bakiye,
            },
            {
                "id": "cari_risk",
                "title": "Cari Risk Limiti & Aşım Raporu",
                "desc": "Tanımlanan kredi/risk limitlerini aşan veya yaklaşan carileri vurgular.",
                "headers": ["Cari Kodu", "Ünvan", "Risk Limiti", "Güncel Bakiye", "Kalan Limit", "Durum"],
                "num_cols": [2, 3, 4],
                "builder": _rep_cari_risk_limit,
            },
            {
                "id": "cari_donem_ozet",
                "title": "Dönem İçi Cari Hareket & Ba/Bs Özeti",
                "desc": "Seçilen tarih aralığında hareket gören carilerin toplam borç ve alacak ciroları.",
                "headers": ["Cari Kodu", "Ünvan", "VKN / TCKN", "İşlem", "Dönem Borç", "Dönem Alacak", "Fark"],
                "num_cols": [3, 4, 5, 6],
                "builder": _rep_cari_babs,
            },
        ],
    },
    "stok": {
        "title": "STK — Stok & Envanter Raporları",
        "reports": [
            {
                "id": "stok_envanter",
                "title": "Stok Envanter & Maliyet Değerleme Raporu",
                "desc": "Mevcut stok miktarlarının alış maliyeti ve potansiyel satış değerlemesi.",
                "headers": ["Stok Kodu", "Stok Adı", "Grup", "Birim", "Miktar", "Birim Maliyet", "Maliyet Değeri", "Satış Değeri"],
                "num_cols": [4, 5, 6, 7],
                "builder": _rep_stok_envanter,
            },
            {
                "id": "stok_kritik",
                "title": "Kritik Stok / Asgari Seviye Uyarı Raporu",
                "desc": "Asgari stok seviyesinin altına düşen malzemeleri ve sipariş açığı miktarını listeler.",
                "headers": ["Stok Kodu", "Stok Adı", "Birim", "Mevcut", "Asgari Seviye", "Eksik Miktar", "Durum"],
                "num_cols": [3, 4, 5],
                "builder": _rep_stok_kritik,
            },
        ],
    },
    "fatura": {
        "title": "FTR — Fatura Raporları",
        "reports": [
            {
                "id": "fatura_liste",
                "title": "Tarih Aralıklı Fatura İcmal & KDV Raporu",
                "desc": "Alış, satış ve iade faturalarının matrah, KDV ve genel toplam icmali.",
                "headers": ["Tarih", "Fatura No", "Tür", "Cari Ünvan", "Matrah", "KDV", "Genel Toplam"],
                "num_cols": [4, 5, 6],
                "builder": _rep_fatura_liste,
            },
        ],
    },
    "irsaliye": {
        "title": "İRS — İrsaliye & Sipariş Raporları",
        "reports": [
            {
                "id": "irsaliye_liste",
                "title": "Sevk İrsaliyesi & Sipariş Takip Raporu",
                "desc": "Açık, kısmi ve faturalanmış irsaliye/sipariş belgelerinin durumu.",
                "headers": ["Tarih", "Belge No", "Kategori", "Cari Ünvan", "Durum", "Toplam Tutar"],
                "num_cols": [5],
                "builder": _rep_irsaliye_liste,
            },
        ],
    },
    "kasa": {
        "title": "KSA — Kasa Raporları",
        "reports": [
            {
                "id": "kasa_durum",
                "title": "Kasa Kartları Bakiye Raporu",
                "desc": "Tüm kasa hesaplarının güncel nakit bakiyeleri.",
                "headers": ["Kasa Kodu", "Kasa Adı", "Döviz", "Güncel Bakiye"],
                "num_cols": [3],
                "builder": _rep_kasa_durum,
            },
            {
                "id": "kasa_hareket",
                "title": "Kasa Tahsilat & Tediye Hareket Raporu",
                "desc": "Tarih aralığındaki kasa giriş/çıkış hareketlerinin dökümü.",
                "headers": ["Tarih", "Kasa", "İşlem Türü", "Açıklama", "Tahsilat (Giriş)", "Tediye (Çıkış)"],
                "num_cols": [4, 5],
                "builder": _rep_kasa_hareket,
            },
        ],
    },
    "banka": {
        "title": "BNK — Banka Raporları",
        "reports": [
            {
                "id": "banka_durum",
                "title": "Banka Hesapları Bakiye & IBAN Raporu",
                "desc": "Kayıtlı banka hesaplarının şube, IBAN ve güncel bakiye bilgileri.",
                "headers": ["Kod", "Banka Adı", "Şube", "IBAN", "Döviz", "Bakiye"],
                "num_cols": [5],
                "builder": _rep_banka_durum,
            },
            {
                "id": "banka_hareket",
                "title": "Banka Hareketleri & Havale/EFT Dökümü",
                "desc": "Tarih aralığındaki banka giriş ve çıkış hareketleri.",
                "headers": ["Tarih", "Banka", "İşlem Türü", "Açıklama", "Giriş", "Çıkış"],
                "num_cols": [4, 5],
                "builder": _rep_banka_hareket,
            },
        ],
    },
    "cek_senet": {
        "title": "ÇEK — Çek & Senet Raporları",
        "reports": [
            {
                "id": "cek_vade",
                "title": "Vade Bazlı Çek / Senet Portföy Raporu",
                "desc": "Vade tarihine göre çek ve senetlerin portföy, ciro ve tahsilat durumu.",
                "headers": ["Evrak No", "Tür", "Yön", "Vade Tarihi", "Cari Ünvan", "Durum", "Tutar"],
                "num_cols": [6],
                "builder": _rep_cek_senet,
            },
        ],
    },
    "gelir_gider": {
        "title": "GDR — Gelir & Gider Fişi Raporları",
        "reports": [
            {
                "id": "gelir_gider_ozet",
                "title": "Gelir & Masraf Fişleri Dökümü",
                "desc": "Tarih aralığındaki masraf ve gelir fişlerinin kategori bazlı listesi.",
                "headers": ["Tarih", "Fiş No", "Tür", "Kategori", "Açıklama", "Tutar"],
                "num_cols": [5],
                "builder": _rep_gelir_gider,
            },
        ],
    },
    "isletme_defteri": {
        "title": "İŞL — İşletme Defteri (DBS) Raporları",
        "reports": [
            {
                "id": "isletme_ozeti",
                "title": "VUK 194 İşletme Hesabı Özeti (Karşılaştırmalı)",
                "desc": "Giderler (Dönem Başı Emtia, Alınan Emtia, Giderler) ve Gelirler (Satılan Emtia, Hasılat, Dönem Sonu Emtia) karşılaştırması.",
                "headers": ["Gider Kalemi", "Gider Tutarı (TL)", "Gelir Kalemi", "Gelir Tutarı (TL)"],
                "num_cols": [1, 3],
                "builder": _rep_isletme,
            },
            {
                "id": "isletme_yanyana",
                "title": "Gelir & Gider Sayfaları Yan Yana Defter Dökümü",
                "desc": "Resmi İşletme Defteri formatında sol sayfada Giderler, sağ sayfada Gelirler yan yana listelenir.",
                "headers": [
                    "G.Sıra", "G.Tarih", "G.Belge No", "Gider Açıklaması", "Gider Matrahı",
                    "H.Sıra", "H.Tarih", "H.Belge No", "Gelir Açıklaması", "Gelir Matrahı",
                ],
                "num_cols": [0, 4, 5, 9],
                "builder": _rep_isletme_yanyana,
            },
            {
                "id": "isletme_gider_detay",
                "title": "Gider Sayfası Detaylı Dökümü (Emtia & Masraf)",
                "desc": "Tüm gider kayıtlarının belge, cari, işlem kodu, matrah, KDV oranı ve toplam bazında detayı.",
                "headers": ["Sıra", "Tarih", "Belge No", "Tür", "Alt Tür", "Kod", "Cari / Ünvan", "Açıklama", "Matrah", "KDV %", "KDV", "Toplam"],
                "num_cols": [0, 8, 9, 10, 11],
                "builder": _rep_isletme_sayfa_detay("GIDER"),
            },
            {
                "id": "isletme_gelir_detay",
                "title": "Gelir Sayfası Detaylı Dökümü (Satış & Hasılat)",
                "desc": "Tüm gelir/hasılat kayıtlarının belge, cari, işlem kodu, matrah, KDV oranı ve toplam bazında detayı.",
                "headers": ["Sıra", "Tarih", "Belge No", "Tür", "Alt Tür", "Kod", "Cari / Ünvan", "Açıklama", "Matrah", "KDV %", "KDV", "Toplam"],
                "num_cols": [0, 8, 9, 10, 11],
                "builder": _rep_isletme_sayfa_detay("GELIR"),
            },
            {
                "id": "isletme_aylik_icmal",
                "title": "Aylık Gelir / Gider, Kâr-Zarar & KDV İcmali",
                "desc": "Aylar bazında alınan emtia, dönem gideri, hasılat, indirilecek/hesaplanan KDV ve net kâr/zarar analizi.",
                "headers": ["Dönem (Ay)", "Alınan Emtia", "Dönem Gideri", "İndirilecek KDV", "Gelir / Hasılat", "Hesaplanan KDV", "Net Kâr / Zarar", "Net KDV"],
                "num_cols": [1, 2, 3, 4, 5, 6, 7],
                "builder": _rep_isletme_aylik,
            },
            {
                "id": "isletme_kdv_oran",
                "title": "KDV Oranlarına Göre Matrah & KDV Analizi",
                "desc": "%0, %1, %10 ve %20 KDV oranlarına göre İndirilecek ve Hesaplanan KDV dağılımı.",
                "headers": ["Sayfa / KDV Türü", "KDV Oranı", "Kayıt Adedi", "Matrah Toplamı", "KDV Tutarı", "Genel Toplam"],
                "num_cols": [1, 2, 3, 4, 5],
                "builder": _rep_isletme_kdv_analiz,
            },
            {
                "id": "isletme_kod_dagilim",
                "title": "İşlem & Hesap Kodu Bazlı Gelir/Gider Dağılımı",
                "desc": "İşletme işlem kodları ve alt türlere göre harcama ve gelir yoğunluğu analizi.",
                "headers": ["Sayfa", "İşlem / Hesap Kodu", "Kayıt Adedi", "Matrah Toplamı", "KDV Toplamı", "Genel Toplam"],
                "num_cols": [2, 3, 4, 5],
                "builder": _rep_isletme_kod_dagilim,
            },
        ],
    },
    "genel_muhasebe": {
        "title": "GMH — Genel Muhasebe & Mizan Raporları",
        "reports": [
            {
                "id": "mizan_cetveli",
                "title": "Genel Mizan Cetveli (TDHP — Tarih Aralıklı)",
                "desc": "Tüm aktif ana ve muavin hesapların borç, alacak ve bakiye toplamları.",
                "headers": ["Hesap Kodu", "Hesap Adı", "Borç Toplamı", "Alacak Toplamı", "Borç Bakiye", "Alacak Bakiye"],
                "num_cols": [2, 3, 4, 5],
                "builder": _rep_mizan,
            },
            {
                "id": "kebir_mizani",
                "title": "Kebir (3 Haneli Ana Hesap) Mizanı",
                "desc": "Yalnızca 3 haneli TDHP ana hesapları bazında özet borç/alacak mizanı.",
                "headers": ["Ana Hesap", "Hesap Adı", "Borç Toplamı", "Alacak Toplamı", "Borç Bakiye", "Alacak Bakiye"],
                "num_cols": [2, 3, 4, 5],
                "builder": _rep_kebir_mizan,
            },
            {
                "id": "bilanco_tablosu",
                "title": "Ayrıntılı Bilanço (Aktif / Pasif Karşılaştırmalı)",
                "desc": "Dönen/Duran Varlıklar ile Kısa/Uzun Vadeli Yabancı Kaynaklar ve Özkaynaklar yan yana.",
                "headers": ["AKTİF (Varlıklar)", "Aktif Tutar (TL)", "PASİF (Kaynaklar)", "Pasif Tutar (TL)"],
                "num_cols": [1, 3],
                "builder": _rep_bilanco,
            },
            {
                "id": "gelir_tablosu",
                "title": "Ayrıntılı Gelir Tablosu (6xx / 7xx Yansıtmalı)",
                "desc": "Brüt satışlardan dönem net kâr/zararına kadar resmi TDHP Gelir Tablosu dökümü.",
                "headers": ["Gelir Tablosu Kalemi", "Seviye", "Tutar (TL)"],
                "num_cols": [2],
                "builder": _rep_gelir_tablosu,
            },
            {
                "id": "yevmiye_satirlar",
                "title": "Yevmiye Defteri Satır Bazlı Hareket Dökümü",
                "desc": "Tüm fiş satırlarını tarih, fiş no, hesap kodu/adı, açıklama ve borç/alacak olarak listeler.",
                "headers": ["Tarih", "Fiş No", "Tür", "Hesap Kodu", "Hesap Adı", "Açıklama", "Borç", "Alacak"],
                "num_cols": [1, 6, 7],
                "builder": _rep_yevmiye_satirlar,
            },
            {
                "id": "yevmiye_fisleri",
                "title": "Yevmiye Fişleri İcmal Raporu",
                "desc": "Tarih aralığındaki mahsup, tahsil, tediye, açılış ve kapanış fişleri.",
                "headers": ["Tarih", "Fiş No", "Fiş Türü", "Kaynak Modül", "Açıklama", "Borç", "Alacak"],
                "num_cols": [1, 5, 6],
                "builder": _rep_yevmiye,
            },
            {
                "id": "sinif_dagilimi",
                "title": "TDHP Hesap Sınıfları (1xx–7xx) Dağılım Analizi",
                "desc": "Varlık, kaynak, gelir ve maliyet hesap sınıflarının toplam borç, alacak ve bakiye ağırlıkları.",
                "headers": ["Hesap Sınıfı", "Aktif Hesap", "Borç Toplamı", "Alacak Toplamı", "Borç Bakiye", "Alacak Bakiye"],
                "num_cols": [1, 2, 3, 4, 5],
                "builder": _rep_sinif_analizi,
            },
        ],
    },
    "personel_bordro": {
        "title": "BRD — Personel & Bordro Raporları",
        "reports": [
            {
                "id": "personel_kadro",
                "title": "Personel Özlük & Kadro Maliyet Raporu",
                "desc": "Aktif/pasif tüm personellerin departman, görev ve brüt ücret listesi.",
                "headers": ["Sicil No", "Ad Soyad", "Departman", "Görev", "İşe Giriş", "Brüt Ücret", "Durum"],
                "num_cols": [5],
                "builder": _rep_personel,
            },
            {
                "id": "bordro_icmal",
                "title": "Tahakkuk Eden Ücret Bordroları İcmali",
                "desc": "Dönem bazlı brüt ücret, SGK işçi payı, gelir vergisi ve net ödenecek toplamları.",
                "headers": ["Dönem", "Ad Soyad", "Gün", "Brüt Ücret", "SGK İşçi", "Gelir Vergisi", "Net Ödenecek"],
                "num_cols": [2, 3, 4, 5, 6],
                "builder": _rep_bordrolar,
            },
        ],
    },
    "demirbas": {
        "title": "DMB — Demirbaş & Amortisman Raporları",
        "reports": [
            {
                "id": "demirbas_envanter",
                "title": "Sabit Kıymet & Amortisman Envanter Raporu",
                "desc": "Demirbaşların alış maliyeti, amortisman oranı, birikmiş amortismanı ve net defter değeri.",
                "headers": ["Kod", "Demirbaş Adı", "Alış Tarihi", "Oran", "Alış Tutarı", "Birikmiş Amort.", "Net Değer"],
                "num_cols": [4, 5, 6],
                "builder": _rep_demirbas,
            },
        ],
    },
    "kira_entegrasyonu": {
        "title": "KRA — Kira Entegrasyonu Raporları",
        "reports": [
            {
                "id": "kira_icmal",
                "title": "Kira Tahakkuk & Stopaj İcmal Raporu",
                "desc": "Gayrimenkul bazlı brüt kira, muhtasar stopaj kesintisi ve net kira ödemeleri.",
                "headers": ["Dönem", "Gayrimenkul", "Mal Sahibi", "Brüt Kira", "Stopaj", "Net Kira", "Durum"],
                "num_cols": [3, 4, 5],
                "builder": _rep_kira,
            },
        ],
    },
    "smm": {
        "title": "SMM — Serbest Meslek Makbuzu Raporları",
        "reports": [
            {
                "id": "smm_liste",
                "title": "Serbest Meslek Makbuzları & Stopaj Raporu",
                "desc": "Kesilen e-SMM makbuzlarının brüt, stopaj, KDV ve net tahsilat dökümü.",
                "headers": ["Tarih", "Makbuz No", "Müşteri Ünvan", "Brüt Ücret", "Stopaj", "KDV", "Net Tahsilat"],
                "num_cols": [3, 4, 5, 6],
                "builder": _rep_smm,
            },
        ],
    },
    "gib_ebelge": {
        "title": "EBL — GİB e-Belge Raporları",
        "reports": [
            {
                "id": "gib_liste",
                "title": "GİB e-Belge & Express Aktarım Raporu",
                "desc": "İndirilen ve işlenen e-Fatura / e-Arşiv belgelerinin durum ve tutar özeti.",
                "headers": ["Tarih", "Belge No", "Belge Türü", "Alıcı / Gönderici", "Durum", "Genel Toplam"],
                "num_cols": [5],
                "builder": _rep_gib_ebelge,
            },
        ],
    },
    "beyannameler": {
        "title": "BYN — Beyanname & Vergi Takvimi Raporları",
        "reports": [
            {
                "id": "beyan_ozet",
                "title": "Dönem Vergi & Beyanname Hazırlık Özeti",
                "desc": "KDV-1, MUHSGK, Geçici Vergi ve Form Ba/Bs için anlık hesaplanan tutarlar.",
                "headers": ["Beyanname", "Yasal Süre", "Hesaplanan / Kapsam", "Dayanak"],
                "num_cols": [2],
                "builder": _rep_beyannameler,
            },
        ],
    },
    "firma_bilgileri": {
        "title": "FRM — Firma, Şube, Ortak & Resmi Evrak Raporları",
        "reports": [
            {
                "id": "firma_kurumsal",
                "title": "Kurumsal Yapı, Şubeler, Ortaklar & Evrak Arşivi",
                "desc": "Firmanın şube, ortaklık yapısı, mali dönemleri ve sertifika/evrak süre takibi.",
                "headers": ["Kategori", "Kod / No / Yıl", "Tanım / Ad Soyad", "Detay / Durum"],
                "num_cols": [],
                "builder": _rep_firma_bilgileri,
            },
        ],
    },
    "finansal_analiz": {
        "title": "ANL — Finansal Tablolar Analizi (Oran / Dikey / Yatay)",
        "reports": [
            {
                "id": "finansal_oranlar",
                "title": "Oran (Rasyo) Analizi — Likidite, Mali Yapı, Devir & Kârlılık",
                "desc": "Cari oran, asit-test, nakit oranı, kaldıraç, alacak/stok devir hızları, kâr marjları, ROA ve ROE analizi.",
                "headers": ["Analiz Grubu", "Rasyo / Oran Adı", "Formül / Dayanak", "Hesaplanan Değer", "Referans Aralık", "Değerlendirme"],
                "num_cols": [3],
                "builder": _rep_finansal_oranlar,
            },
            {
                "id": "dikey_bilanco",
                "title": "Bilanço Dikey Yüzde Analizi (Aktif & Pasif = %100)",
                "desc": "Dönen/Duran varlıklar ile KVYK/UVYK/Özkaynak kalemlerinin grup içi ve toplam içindeki yüzde payları.",
                "headers": ["Bilanço Bölümü", "Kalem", "Tutar (TL)", "Grup İçi Pay (%)", "Genel Pay (%)"],
                "num_cols": [2, 3, 4],
                "builder": _rep_dikey_bilanco,
            },
            {
                "id": "dikey_gelir_tablosu",
                "title": "Gelir Tablosu Dikey Analizi (Net Satışlar = %100)",
                "desc": "Maliyet, faaliyet giderleri, finansman ve net kâr kalemlerinin net satışlara oranı.",
                "headers": ["Gelir Tablosu Kalemi", "Seviye", "Tutar (TL)", "Net Satışlara Oranı (%)"],
                "num_cols": [2, 3],
                "builder": _rep_dikey_gelir_tablosu,
            },
            {
                "id": "yatay_trend",
                "title": "Aylık Yatay Trend & Değişim Analizi",
                "desc": "Aylar bazında brüt gelir, maliyet/gider, net kâr ve bir önceki aya göre tutar/yüzde değişim.",
                "headers": ["Dönem (Ay)", "Gelir (60x/64x)", "Maliyet & Gider (62x/63x/7xx)", "Net Kâr / Zarar", "Önceki Aya Fark", "Değişim (%)"],
                "num_cols": [1, 2, 3, 4, 5],
                "builder": _rep_yatay_trend,
            },
            {
                "id": "satislarin_maliyeti",
                "title": "Satışların Maliyeti Tablosu (MSUGT)",
                "desc": "Üretim, ticari mal ve hizmet satış maliyetlerinin (150-153, 710-740, 620-623) resmi MSUGT formatında dökümü.",
                "headers": ["Bölüm", "Maliyet Kalemi", "Tutar (TL)"],
                "num_cols": [2],
                "builder": _rep_satislarin_maliyeti_tablosu,
            },
            {
                "id": "nakit_akim",
                "title": "Nakit Akım Tablosu",
                "desc": "İşletme, yatırım ve finansman faaliyetlerinden kaynaklanan nakit giriş/çıkışları ile dönem sonu nakit mutabakatı.",
                "headers": ["Faaliyet Grubu", "Nakit Akım Kalemi", "Tutar (TL)"],
                "num_cols": [2],
                "builder": _rep_nakit_akim_tablosu,
            },
            {
                "id": "fon_akim",
                "title": "Fon Akım Tablosu",
                "desc": "Dönem içi fon kaynakları (faaliyet kârı, borç/sermaye artışı) ve fon kullanımlarının (yatırım, borç ödeme, kâr payı) dengesi.",
                "headers": ["Bölüm", "Fon Kaynağı / Kullanımı", "Tutar (TL)"],
                "num_cols": [2],
                "builder": _rep_fon_akim_tablosu,
            },
            {
                "id": "ozkaynak_degisim",
                "title": "Özkaynaklar Değişim Tablosu",
                "desc": "Sermaye, sermaye/kâr yedekleri, geçmiş yıllar kâr/zararları ve dönem net kârının dönem başı-değişim-dönem sonu hareketleri.",
                "headers": ["Hesap Kodu", "Özkaynak Kalemi", "Dönem Başı", "Dönem İçi Değişim", "Dönem Sonu"],
                "num_cols": [2, 3, 4],
                "builder": _rep_ozkaynak_degisim_tablosu,
            },
            {
                "id": "nis_degisim",
                "title": "Net İşletme Sermayesi Değişim Tablosu",
                "desc": "Dönen varlıklar ve kısa vadeli yabancı kaynaklardaki değişimlerin net işletme sermayesine etkisinin analizi.",
                "headers": ["Grup", "İşletme Sermayesi Kalemi", "Tutar (TL)"],
                "num_cols": [2],
                "builder": _rep_nis_degisim_tablosu,
            },
            {
                "id": "kar_dagitim",
                "title": "Kâr Dağıtım Tablosu",
                "desc": "Dönem kârının vergi, yasal yedek akçeler (TTK m.519), ortaklara temettü ve dağıtılmayan kârlar bazında dağıtımı.",
                "headers": ["Bölüm", "Kâr Dağıtım Kalemi", "Tutar (TL)"],
                "num_cols": [2],
                "builder": _rep_kar_dagitim_tablosu,
            },
        ],
    },
}


# Alias eşleştirmeleri
MODULE_KEY_ALIASES: dict[str, str] = {
    "muhasebe": "genel_muhasebe",
    "mizan_mali": "genel_muhasebe",
    "isletme": "isletme_defteri",
    "bordro": "personel_bordro",
    "personel": "personel_bordro",
    "kira": "kira_entegrasyonu",
    "serbest_meslek": "smm",
    "serbest_meslek_makbuzu": "smm",
    "ebelge": "gib_ebelge",
    "express_aktarim": "gib_ebelge",
    "beyanname": "beyannameler",
}


class DipnotEditDialog(QtWidgets.QDialog):
    """Dipnot veya Finansal Yorum ekleme / düzenleme penceresi."""

    def __init__(
        self,
        dipnot_no: int = 1,
        tur: str = "DIPNOT",
        baslik: str = "",
        icerik: str = "",
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Dipnot / Yorum Düzenle")
        self.resize(520, 320)
        lay = QtWidgets.QVBoxLayout(self)

        form = QtWidgets.QFormLayout()
        self.spn_no = QtWidgets.QSpinBox()
        self.spn_no.setRange(1, 999)
        self.spn_no.setValue(max(1, int(dipnot_no)))

        self.cmb_tur = QtWidgets.QComboBox()
        self.cmb_tur.addItem("📌 Dipnot", "DIPNOT")
        self.cmb_tur.addItem("💬 Finansal Yorum", "YORUM")
        t_idx = self.cmb_tur.findData(tur)
        if t_idx >= 0:
            self.cmb_tur.setCurrentIndex(t_idx)

        self.txt_baslik = QtWidgets.QLineEdit(baslik)
        self.txt_baslik.setPlaceholderText("Dipnot veya yorum başlığı...")

        self.txt_icerik = QtWidgets.QPlainTextEdit(icerik)
        self.txt_icerik.setPlaceholderText("Dipnot açıklaması veya finansal değerlendirme yorumu...")

        form.addRow("Sıra / No:", self.spn_no)
        form.addRow("Tür:", self.cmb_tur)
        form.addRow("Başlık:", self.txt_baslik)
        form.addRow("İçerik:", self.txt_icerik)
        lay.addLayout(form)

        btns = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel
        )
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

    def values(self) -> tuple[int, str, str, str]:
        return (
            int(self.spn_no.value()),
            str(self.cmb_tur.currentData() or "DIPNOT"),
            self.txt_baslik.text().strip(),
            self.txt_icerik.toPlainText().strip(),
        )


class DipnotlarPanel(QtWidgets.QGroupBox):
    """Mali tabloların otomatik oluşturulan ve düzenlenebilen Dipnot & Yorum paneli."""

    degisti = QtCore.pyqtSignal()

    def __init__(self, repo: Repository, firma_id: int, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__("📝 Tablo Dipnotları ve Finansal Yorumlar (Otomatik + Düzenlenebilir)", parent)
        self.repo = repo
        self.firma_id = int(firma_id)
        self._tablo_kodu = ""
        self._d1 = ""
        self._d2 = ""
        self._items: list[dict[str, Any]] = []
        self._build_ui()

    def _build_ui(self) -> None:
        vl = QtWidgets.QVBoxLayout(self)
        vl.setContentsMargins(6, 6, 6, 6)
        vl.setSpacing(4)

        bar = QtWidgets.QHBoxLayout()
        btn_ekle = QtWidgets.QPushButton("➕ Ekle")
        btn_ekle.clicked.connect(self.add_item)
        btn_duzenle = QtWidgets.QPushButton("✏️ Düzenle")
        btn_duzenle.clicked.connect(self.edit_selected)
        btn_sil = QtWidgets.QPushButton("🗑️ Sil")
        btn_sil.clicked.connect(self.delete_selected)
        btn_oto = QtWidgets.QPushButton("🔄 Otomatik Yeniden Oluştur")
        btn_oto.setToolTip("Mevcut canlı muhasebe verilerinden otomatik dipnot ve yorumları yeniden üretir")
        btn_oto.clicked.connect(self.reset_auto)
        bar.addWidget(btn_ekle)
        bar.addWidget(btn_duzenle)
        bar.addWidget(btn_sil)
        bar.addStretch(1)
        bar.addWidget(btn_oto)
        vl.addLayout(bar)

        self.tbl = QtWidgets.QTableWidget(0, 4)
        self.tbl.setHorizontalHeaderLabels(["No", "Tür", "Başlık", "Açıklama / Yorum"])
        self.tbl.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl.setAlternatingRowColors(True)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl.horizontalHeader().setSectionResizeMode(2, QtWidgets.QHeaderView.ResizeToContents)
        self.tbl.horizontalHeader().setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        self.tbl.itemDoubleClicked.connect(lambda _it: self.edit_selected())
        vl.addWidget(self.tbl, 1)

    def load_for_table(self, tablo_kodu: str, d1: str = "", d2: str = "") -> None:
        self._tablo_kodu = tablo_kodu
        self._d1 = d1
        self._d2 = d2
        self._items = self.repo.get_tablo_dipnotlar(self.firma_id, tablo_kodu, d1, d2)
        self._render()

    def _render(self) -> None:
        self.tbl.setRowCount(len(self._items))
        for r, d in enumerate(self._items):
            no_it = QtWidgets.QTableWidgetItem(str(d.get("dipnot_no", r + 1)))
            no_it.setTextAlignment(QtCore.Qt.AlignCenter)
            tur_lbl = "💬 Yorum" if d.get("tur") == "YORUM" else "📌 Dipnot"
            self.tbl.setItem(r, 0, no_it)
            self.tbl.setItem(r, 1, QtWidgets.QTableWidgetItem(tur_lbl))
            self.tbl.setItem(r, 2, QtWidgets.QTableWidgetItem(str(d.get("baslik", ""))))
            self.tbl.setItem(r, 3, QtWidgets.QTableWidgetItem(str(d.get("icerik", ""))))

    def add_item(self) -> None:
        if not self._tablo_kodu:
            return
        next_no = max((int(d.get("dipnot_no", 0)) for d in self._items), default=0) + 1
        dlg = DipnotEditDialog(dipnot_no=next_no, parent=self)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            no, tur, baslik, icerik = dlg.values()
            if not baslik and not icerik:
                return
            self.repo.save_tablo_dipnot(self.firma_id, self._tablo_kodu, baslik, icerik, tur=tur, dipnot_no=no)
            self.load_for_table(self._tablo_kodu, self._d1, self._d2)
            self.degisti.emit()

    def edit_selected(self) -> None:
        r = self.tbl.currentRow()
        if r < 0 or r >= len(self._items):
            return
        d = self._items[r]
        dlg = DipnotEditDialog(
            dipnot_no=int(d.get("dipnot_no", 1)),
            tur=str(d.get("tur", "DIPNOT")),
            baslik=str(d.get("baslik", "")),
            icerik=str(d.get("icerik", "")),
            parent=self,
        )
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            no, tur, baslik, icerik = dlg.values()
            if not baslik and not icerik:
                return
            self.repo.save_tablo_dipnot(
                self.firma_id,
                self._tablo_kodu,
                baslik,
                icerik,
                tur=tur,
                dipnot_no=no,
                dipnot_id=int(d["id"]),
            )
            self.load_for_table(self._tablo_kodu, self._d1, self._d2)
            self.degisti.emit()

    def delete_selected(self) -> None:
        r = self.tbl.currentRow()
        if r < 0 or r >= len(self._items):
            return
        self.repo.delete_tablo_dipnot(int(self._items[r]["id"]))
        self.load_for_table(self._tablo_kodu, self._d1, self._d2)
        self.degisti.emit()

    def reset_auto(self) -> None:
        if not self._tablo_kodu:
            return
        self._items = self.repo.reset_tablo_dipnotlar(self.firma_id, self._tablo_kodu, self._d1, self._d2)
        self._render()
        self.degisti.emit()

    def to_html(self) -> str:
        if not self._items:
            return ""
        parts = ["<h3 style='margin-top:16px;'>Dipnotlar ve Finansal Yorumlar</h3><ul>"]
        for d in self._items:
            etiket = "Yorum" if d.get("tur") == "YORUM" else "Dipnot"
            parts.append(
                f"<li><b>[{etiket} {d.get('dipnot_no')}] {d.get('baslik')}:</b> {d.get('icerik')}</li>"
            )
        parts.append("</ul>")
        return "".join(parts)


class ModulRaporlarWidget(QtWidgets.QWidget):
    """Her modülün içine sekme olarak gömülebilen ortak Raporlar Ekranı."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        module_key: str,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = int(firma_id)
        self.module_key = MODULE_KEY_ALIASES.get(module_key, module_key)
        self._last_headers: list[str] = []
        self._last_rows: list[list[str]] = []
        self._last_num_cols: list[int] = []
        self._last_title: str = ""
        self._last_tablo_kodu: str = ""
        self._build_ui()
        self.set_module(self.module_key)

    def _build_ui(self) -> None:
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(8)

        # Filtre ve aksiyon çubuğu
        filter_bar = QtWidgets.QHBoxLayout()
        filter_bar.setSpacing(6)

        firma = self.repo.get_firma(self.firma_id) or {}
        yil = int(firma.get("donem_yili", date.today().year) or date.today().year)

        filter_bar.addWidget(QtWidgets.QLabel("Başlangıç:"))
        self.dt_bas = QtWidgets.QDateEdit(QtCore.QDate(yil, 1, 1))
        self.dt_bas.setCalendarPopup(True)
        self.dt_bas.setDisplayFormat("yyyy-MM-dd")
        filter_bar.addWidget(self.dt_bas)

        filter_bar.addWidget(QtWidgets.QLabel("Bitiş:"))
        self.dt_bit = QtWidgets.QDateEdit(QtCore.QDate(yil, 12, 31))
        self.dt_bit.setCalendarPopup(True)
        self.dt_bit.setDisplayFormat("yyyy-MM-dd")
        filter_bar.addWidget(self.dt_bit)

        self.txt_ara = QtWidgets.QLineEdit()
        self.txt_ara.setPlaceholderText("🔎 Rapor içinde ara / filtrele...")
        self.txt_ara.setClearButtonEnabled(True)
        self.txt_ara.returnPressed.connect(self.run_selected_report)
        filter_bar.addWidget(self.txt_ara, 1)

        self.btn_calistir = QtWidgets.QPushButton("📊 Raporu Oluştur [F5]")
        self.btn_calistir.setObjectName("PrimaryBtn")
        self.btn_calistir.clicked.connect(self.run_selected_report)
        filter_bar.addWidget(self.btn_calistir)

        self.btn_yazdir = QtWidgets.QPushButton("🖨️ Yazdır / HTML")
        self.btn_yazdir.clicked.connect(self.print_html)
        filter_bar.addWidget(self.btn_yazdir)

        self.btn_csv = QtWidgets.QPushButton("📥 Excel / CSV")
        self.btn_csv.clicked.connect(self.export_csv)
        filter_bar.addWidget(self.btn_csv)
        root.addLayout(filter_bar)

        # Ana bölme: Sol rapor listesi + Sağ sonuç tablosu
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        left_box = QtWidgets.QGroupBox("Modül Raporları")
        left_box.setMinimumWidth(260)
        left_vl = QtWidgets.QVBoxLayout(left_box)
        left_vl.setContentsMargins(6, 8, 6, 6)
        self.lst_raporlar = QtWidgets.QListWidget()
        self.lst_raporlar.currentRowChanged.connect(lambda _idx: self.run_selected_report())
        left_vl.addWidget(self.lst_raporlar, 1)

        self.lbl_rapor_aciklama = QtWidgets.QLabel("")
        self.lbl_rapor_aciklama.setWordWrap(True)
        self.lbl_rapor_aciklama.setStyleSheet(
            "background:#F8FAFC; border:1px solid #CBD5E1; border-radius:4px; padding:6px; color:#334155; font-size:11px;"
        )
        left_vl.addWidget(self.lbl_rapor_aciklama)
        splitter.addWidget(left_box)

        right_w = QtWidgets.QWidget()
        right_vl = QtWidgets.QVBoxLayout(right_w)
        right_vl.setContentsMargins(0, 0, 0, 0)
        right_vl.setSpacing(6)

        # KPI şeridi
        kpi_row = QtWidgets.QHBoxLayout()
        self.kpi_labels: list[QtWidgets.QLabel] = []
        for _ in range(3):
            lbl = QtWidgets.QLabel("-")
            lbl.setStyleSheet(
                "background:#EFF6FF; border:1px solid #BFDBFE; border-radius:5px; "
                "padding:6px 10px; font-weight:bold; color:#1E3A8A;"
            )
            kpi_row.addWidget(lbl, 1)
            self.kpi_labels.append(lbl)
        right_vl.addLayout(kpi_row)

        v_split = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        self.tbl_rapor = QtWidgets.QTableWidget(0, 0)
        self.tbl_rapor.setAlternatingRowColors(True)
        self.tbl_rapor.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tbl_rapor.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tbl_rapor.setSortingEnabled(True)
        self.tbl_rapor.verticalHeader().setVisible(False)
        v_split.addWidget(self.tbl_rapor)

        self.dipnot_panel = DipnotlarPanel(self.repo, self.firma_id, self)
        v_split.addWidget(self.dipnot_panel)
        v_split.setStretchFactor(0, 3)
        v_split.setStretchFactor(1, 1)
        right_vl.addWidget(v_split, 1)

        self.lbl_ozet_alt = QtWidgets.QLabel("")
        self.lbl_ozet_alt.setStyleSheet("font-weight:bold; color:#0F172A; padding:3px;")
        right_vl.addWidget(self.lbl_ozet_alt)

        splitter.addWidget(right_w)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        root.addWidget(splitter, 1)

    def set_module(self, module_key: str) -> None:
        self.module_key = MODULE_KEY_ALIASES.get(module_key, module_key)
        meta = MODULE_REPORT_DEFS.get(self.module_key, MODULE_REPORT_DEFS["genel"])
        self.lst_raporlar.blockSignals(True)
        self.lst_raporlar.clear()
        for rep in meta["reports"]:
            item = QtWidgets.QListWidgetItem(f"📄 {rep['title']}")
            item.setData(QtCore.Qt.UserRole, rep)
            self.lst_raporlar.addItem(item)
        self.lst_raporlar.blockSignals(False)
        if self.lst_raporlar.count() > 0:
            self.lst_raporlar.setCurrentRow(0)
            self.run_selected_report()

    def refresh_all(self) -> None:
        self.run_selected_report()

    def run_selected_report(self) -> None:
        item = self.lst_raporlar.currentItem()
        if not item:
            return
        rep = item.data(QtCore.Qt.UserRole)
        if not rep:
            return
        self.lbl_rapor_aciklama.setText(rep.get("desc", ""))
        d1 = self.dt_bas.date().toString("yyyy-MM-dd")
        d2 = self.dt_bit.date().toString("yyyy-MM-dd")
        arama = self.txt_ara.text()

        builder: Callable[..., tuple[list[list[str]], list[tuple[str, str]], str]] = rep["builder"]
        rows, kpis, summary_text = builder(self.repo, self.firma_id, d1, d2, arama)
        headers: list[str] = rep["headers"]
        num_cols: list[int] = rep.get("num_cols", [])

        self._last_headers = headers
        self._last_rows = rows
        self._last_num_cols = num_cols
        self._last_title = rep["title"]
        self._last_tablo_kodu = str(rep.get("id", ""))

        for idx, lbl in enumerate(self.kpi_labels):
            if idx < len(kpis):
                k, v = kpis[idx]
                lbl.setText(f"{k}: {v}")
                lbl.setVisible(True)
            else:
                lbl.setVisible(False)

        self.tbl_rapor.setSortingEnabled(False)
        self.tbl_rapor.clear()
        self.tbl_rapor.setColumnCount(len(headers))
        self.tbl_rapor.setHorizontalHeaderLabels(headers)
        self.tbl_rapor.setRowCount(len(rows))
        for r_i, row in enumerate(rows):
            for c_i, val in enumerate(row):
                it = QtWidgets.QTableWidgetItem(str(val))
                if c_i in num_cols:
                    it.setTextAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
                self.tbl_rapor.setItem(r_i, c_i, it)
        header = self.tbl_rapor.horizontalHeader()
        for c_i in range(len(headers)):
            mode = QtWidgets.QHeaderView.Stretch if c_i in (0, 1) and len(headers) <= 5 else QtWidgets.QHeaderView.ResizeToContents
            header.setSectionResizeMode(c_i, mode)
        if headers:
            header.setStretchLastSection(True)
        self.tbl_rapor.setSortingEnabled(True)
        self.lbl_ozet_alt.setText(f"{summary_text}   |   Toplam Satır: {len(rows)}")
        self.dipnot_panel.load_for_table(self._last_tablo_kodu, d1, d2)

    def print_html(self) -> None:
        if not self._last_headers:
            self.run_selected_report()
        firma = self.repo.get_firma(self.firma_id) or {}
        d1 = self.dt_bas.date().toString("yyyy-MM-dd")
        d2 = self.dt_bit.date().toString("yyyy-MM-dd")
        ths = "".join(f"<th>{h}</th>" for h in self._last_headers)
        trs = []
        for row in self._last_rows:
            tds = []
            for c_i, val in enumerate(row):
                cls = " class='num'" if c_i in self._last_num_cols else ""
                tds.append(f"<td{cls}>{val}</td>")
            trs.append(f"<tr>{''.join(tds)}</tr>")
        dipnot_html = self.dipnot_panel.to_html()
        govde = (
            f"<table><thead><tr>{ths}</tr></thead>"
            f"<tbody>{''.join(trs)}</tbody></table>"
            f"<p style='margin-top:10px; font-weight:bold;'>{self.lbl_ozet_alt.text()}</p>"
            f"{dipnot_html}"
        )
        html = build_report_html(firma, self._last_title or "Modül Raporu", f"Dönem Aralığı: {d1} - {d2}", govde)
        HtmlReportDialog(self._last_title or "Rapor Önizleme", html, self).exec_()

    def export_csv(self) -> None:
        if not self._last_headers:
            self.run_selected_report()
        export_table_to_csv(self, self.tbl_rapor, f"{self.module_key}_raporu.csv")


class GenelRaporlarWidget(QtWidgets.QWidget):
    """ZirvePardus Genel Raporlar Merkezi (Tüm Modüller & Konsolide Raporlar)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        close_cb: Callable[[], None] | None = None,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.repo = repo
        self.firma_id = int(firma_id)
        self.close_cb = close_cb
        self._build_ui()

    def _build_ui(self) -> None:
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # Üst Başlık
        hdr = QtWidgets.QHBoxLayout()
        lbl = QtWidgets.QLabel("📊 GENEL RAPORLAR MERKEZİ (TÜM MODÜLLER & YÖNETİCİ ÖZETİ)")
        lbl.setStyleSheet("font-size:15px; font-weight:bold; color:#16324F;")
        hdr.addWidget(lbl)
        hdr.addStretch()

        btn_konsolide = QtWidgets.QPushButton("📑 Tüm Modüller Konsolide Özet (HTML)")
        btn_konsolide.setObjectName("PrimaryBtn")
        btn_konsolide.clicked.connect(self.print_consolidated_report)
        hdr.addWidget(btn_konsolide)

        if self.close_cb:
            btn_kapat = QtWidgets.QPushButton("Kapat [Esc]")
            btn_kapat.clicked.connect(self.close_cb)
            hdr.addWidget(btn_kapat)
        root.addLayout(hdr)

        # Sol Modül Seçici + Sağ Rapor Workspace
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)

        left_box = QtWidgets.QGroupBox("Modül / Rapor Kategorisi")
        left_vl = QtWidgets.QVBoxLayout(left_box)
        left_vl.setContentsMargins(6, 8, 6, 6)
        self.lst_moduller = QtWidgets.QListWidget()
        for key, meta in MODULE_REPORT_DEFS.items():
            it = QtWidgets.QListWidgetItem(meta["title"])
            it.setData(QtCore.Qt.UserRole, key)
            self.lst_moduller.addItem(it)
        self.lst_moduller.currentRowChanged.connect(self._on_module_selected)
        left_vl.addWidget(self.lst_moduller, 1)
        splitter.addWidget(left_box)

        self.rapor_widget = ModulRaporlarWidget(self.repo, self.firma_id, "genel", self)
        splitter.addWidget(self.rapor_widget)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 4)
        root.addWidget(splitter, 1)

        self.fkey_bar = FunctionKeyBar(
            self,
            [
                ("F5", "Raporu Yenile", self.rapor_widget.run_selected_report),
                ("F9", "HTML / Yazdır", self.rapor_widget.print_html),
                ("F10", "Excel / CSV", self.rapor_widget.export_csv),
                ("Esc", "Kapat", self.close_cb or (lambda: None)),
            ],
        )
        root.addWidget(self.fkey_bar)

        if self.lst_moduller.count() > 0:
            self.lst_moduller.setCurrentRow(0)

    def _on_module_selected(self, row: int) -> None:
        if row < 0:
            return
        it = self.lst_moduller.item(row)
        if not it:
            return
        mkey = it.data(QtCore.Qt.UserRole)
        if mkey:
            self.rapor_widget.set_module(mkey)

    def refresh_all(self) -> None:
        self.rapor_widget.refresh_all()

    def print_consolidated_report(self) -> None:
        firma = self.repo.get_firma(self.firma_id) or {}
        d1 = self.rapor_widget.dt_bas.date().toString("yyyy-MM-dd")
        d2 = self.rapor_widget.dt_bit.date().toString("yyyy-MM-dd")
        sections: list[str] = []
        for key, meta in MODULE_REPORT_DEFS.items():
            rep = meta["reports"][0]
            rows, _kpis, summary_text = rep["builder"](self.repo, self.firma_id, d1, d2, "")
            ths = "".join(f"<th>{h}</th>" for h in rep["headers"])
            num_cols = rep.get("num_cols", [])
            trs = []
            for row in rows[:25]:
                tds = "".join(
                    f"<td{' class=\"num\"' if c_i in num_cols else ''}>{val}</td>"
                    for c_i, val in enumerate(row)
                )
                trs.append(f"<tr>{tds}</tr>")
            if not trs:
                trs.append(f"<tr><td colspan='{len(rep['headers'])}'>Kayıt bulunamadı.</td></tr>")
            sections.append(
                f"<h3 style='color:#16324F; margin-top:16px;'>{meta['title']} — {rep['title']}</h3>"
                f"<table><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table>"
                f"<p style='font-size:10px; color:#475569;'><i>{summary_text}</i></p>"
            )
        html = build_report_html(
            firma,
            "Tüm Modüller Konsolide Yönetici Raporu",
            f"Dönem Aralığı: {d1} - {d2}",
            "".join(sections),
        )
        HtmlReportDialog("Konsolide Yönetici Raporu", html, self).exec_()


class ModulRaporlarDialog(QtWidgets.QDialog):
    """Tek pencereli modül raporları ekranı (sekmesiz modüller için)."""

    def __init__(
        self,
        repo: Repository,
        firma_id: int,
        module_key: str,
        parent: QtWidgets.QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        mkey = MODULE_KEY_ALIASES.get(module_key, module_key)
        meta = MODULE_REPORT_DEFS.get(mkey, MODULE_REPORT_DEFS["genel"])
        self.setWindowTitle(f"📊 {meta['title']}")
        self.resize(1020, 620)
        vl = QtWidgets.QVBoxLayout(self)
        vl.setContentsMargins(8, 8, 8, 8)
        self.rapor_widget = ModulRaporlarWidget(repo, firma_id, mkey, self)
        vl.addWidget(self.rapor_widget, 1)
        btns = QtWidgets.QHBoxLayout()
        btns.addStretch()
        btn_kapat = QtWidgets.QPushButton("Kapat [Esc]")
        btn_kapat.clicked.connect(self.accept)
        btns.addWidget(btn_kapat)
        vl.addLayout(btns)


def attach_raporlar_tab(
    tab_widget: QtWidgets.QTabWidget,
    repo: Repository,
    firma_id: int,
    module_key: str,
) -> ModulRaporlarWidget:
    """Bir modülün QTabWidget bileşeninin sonuna '📊 Raporlar' sekmesi ekler."""
    w = ModulRaporlarWidget(repo, firma_id, module_key, tab_widget)
    tab_widget.addTab(w, "📊 Raporlar")
    return w

