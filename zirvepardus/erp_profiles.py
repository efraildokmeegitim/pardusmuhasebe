"""Pardus Muhasebe Çoklu ERP Arayüz Profilleri ve Modül Eşleme Sözlüğü.

Bu modül aynı muhasebe/SQLite çekirdeği üzerinde üç farklı sektörel arayüz
deneyimi sunmak için profil metadata'sı, modül eşlemeleri (Logo Tiger 3 ağaç
hiyerarşisi ve Mikro Jump/Fly menü kodları) ile kısayol karşılaştırma tablosu
sağlar.
"""

from __future__ import annotations

from typing import Any


ERP_PROFILES: dict[str, dict[str, str]] = {
    "KLASIK": {
        "kod": "KLASIK",
        "ad": "Klasik Finansman",
        "kisa_ad": "Klasik",
        "badge": "PM",
        "aciklama": "Mevcut Pardus Muhasebe klasik sekme ve şerit düzeni",
        "vurgu_renk": "#16324F",
        "ikincil_renk": "#2E7D32",
    },
    "LOGO_TIGER": {
        "kod": "LOGO_TIGER",
        "ad": "Logo Tiger 3 Stili",
        "kisa_ad": "Logo Tiger",
        "badge": "LT",
        "aciklama": "Sol modül ağacı, Ana Kayıtlar / Hareketler / Raporlar ve F9/Ins/F2 odaklı görünüm",
        "vurgu_renk": "#1B365D",
        "ikincil_renk": "#E65100",
    },
    "MIKRO": {
        "kod": "MIKRO",
        "ad": "Mikro Jump / Fly Stili",
        "kisa_ad": "Mikro",
        "badge": "MK",
        "aciklama": "6 haneli menü kodları (011100, 061100, 081000), hızlı kod arama ve Alt+K/Alt+S kısayolları",
        "vurgu_renk": "#263238",
        "ikincil_renk": "#00838F",
    },
}


# Tüm modüllerin üç ERP profilindeki karşılıkları
MODULE_PROFILE_META: dict[str, dict[str, Any]] = {
    "doviz": {
        "klasik_ad": "TCMB Döviz Kurları",
        "logo_grup": "Ana Kayıtlar & Finans",
        "logo_ad": "Döviz Kurları (TCMB Tablosu)",
        "mikro_grup": "03 • Finans & Kasa/Banka",
        "mikro_kod": "035100",
        "mikro_ad": "035100 • Günlük Döviz Kurları Tablosu",
        "kisayollar": {
            "KLASIK": "Kur İndir • Efektif Alış/Satış",
            "LOGO_TIGER": "F9 Günlük Kur Al",
            "MIKRO": "035100 • Alt+K Kurları Al",
        },
    },
    "babs": {
        "klasik_ad": "Form Ba / Form Bs Mutabakatı",
        "logo_grup": "Beyanname & e-Dönüşüm",
        "logo_ad": "Form Ba / Bs Bildirim & Mutabakat",
        "mikro_grup": "09 • Beyannameler & e-Devlet",
        "mikro_kod": "095100",
        "mikro_ad": "095100 • Form Ba & Bs Hazırlama & Mutabakat",
        "kisayollar": {
            "KLASIK": "Hadleri Hesapla • Mektup Yazdır",
            "LOGO_TIGER": "F9 Ba/Bs İcmali • Mektup Hazırla",
            "MIKRO": "095100 • Alt+H Hesapla • Alt+M Mektup",
        },
    },
    "hizli_satis": {
        "klasik_ad": "Hızlı Satış (POS)",
        "logo_grup": "Satış & Satınalma",
        "logo_ad": "Hızlı Satış & Perakende POS",
        "mikro_grup": "06 • Fatura & İrsaliye",
        "mikro_kod": "067100",
        "mikro_ad": "067100 • Hızlı Satış & Perakende Kasa Terminali",
        "kisayollar": {
            "KLASIK": "POS Başlat • Çift Yönlü Senkronizasyon",
            "LOGO_TIGER": "Ins Hızlı Satış • F9 Z-Raporu & İcmal",
            "MIKRO": "067100 • Alt+K Kasa Satış • F10 Barkod/Stok",
        },
    },
    "cari": {
        "klasik_ad": "Cari Hesaplar",
        "logo_grup": "Ana Kayıtlar & Finans",
        "logo_ad": "Cari Hesap Kartları (041110)",
        "mikro_grup": "04 • Cari Hesap Yönetimi",
        "mikro_kod": "041110",
        "mikro_ad": "041110 • Cari Hesap Tanıtım Kartı",
        "kisayollar": {
            "KLASIK": "F3 Yeni Kart • F4 Ekstre • F5 Fiş",
            "LOGO_TIGER": "Ins Ekle • F9 Hareketler • F10 Kart Listesi",
            "MIKRO": "041110 • F10 Rehber • Alt+K Kaydet",
        },
    },
    "cari_ekstre": {
        "klasik_ad": "Cari Hesap Ekstresi",
        "logo_grup": "Ana Kayıtlar & Finans",
        "logo_ad": "Cari Hesap Hareketleri & Ekstre (041210)",
        "mikro_grup": "04 • Cari Hesap Yönetimi",
        "mikro_kod": "041210",
        "mikro_ad": "041210 • Cari Hesap Hareket Föyü & Ekstre",
        "kisayollar": {
            "KLASIK": "F4 Ekstre • F8 Yazdır • Ctrl+B Mutabakat",
            "LOGO_TIGER": "F9 Ekstre • Tarih Aralığı Filtresi",
            "MIKRO": "041210 • Alt+E Ekstre Al • F8 Yazdır",
        },
    },
    "cari_saticilar": {
        "klasik_ad": "Satıcı / Plasiyer Tanımları",
        "logo_grup": "Ana Kayıtlar & Finans",
        "logo_ad": "Satış Elemanları (Plasiyerler) (041310)",
        "mikro_grup": "04 • Cari Hesap Yönetimi",
        "mikro_kod": "041310",
        "mikro_ad": "041310 • Satıcı & Plasiyer Kartları Tanıtımı",
        "kisayollar": {
            "KLASIK": "F3 Yeni Satıcı • Ciro/Komisyon Takibi",
            "LOGO_TIGER": "Ins Satış Elemanı Ekle",
            "MIKRO": "041310 • Alt+K Kaydet",
        },
    },
    "cari_rapor": {
        "klasik_ad": "Cari Bakiye & Yaşlandırma",
        "logo_grup": "Raporlar & Analiz",
        "logo_ad": "Cari Hesap Borç/Alacak Bakiye Listesi (044100)",
        "mikro_grup": "04 • Cari Hesap Yönetimi",
        "mikro_kod": "044100",
        "mikro_ad": "044100 • Cari Bakiye & Vade Yaşlandırma Raporu",
        "kisayollar": {
            "KLASIK": "CSV / PDF Aktar • Bakiye Filtrele",
            "LOGO_TIGER": "F9 Bakiye Raporu • Vade Dağılımı",
            "MIKRO": "044100 • Alt+R Raporla",
        },
    },
    "stok": {
        "klasik_ad": "Stok / Envanter",
        "logo_grup": "Malzeme Yönetimi",
        "logo_ad": "Malzeme Kartları (011100)",
        "mikro_grup": "01 • Stok Yönetimi",
        "mikro_kod": "011100",
        "mikro_ad": "011100 • Stok Tanıtım Kartı & Envanter",
        "kisayollar": {
            "KLASIK": "F3 Yeni Stok • F4 Hareket",
            "LOGO_TIGER": "Ins Malzeme Ekle • F9 Ambar/Hareket",
            "MIKRO": "011100 • F10 Stok Rehber • Alt+K Kaydet",
        },
    },
    "stok_hareket": {
        "klasik_ad": "Stok Hareket Ekstresi",
        "logo_grup": "Malzeme Yönetimi",
        "logo_ad": "Malzeme Hareket Föyü (Ekstre) (012100)",
        "mikro_grup": "01 • Stok Yönetimi",
        "mikro_kod": "012100",
        "mikro_ad": "012100 • Stok Hareket Föyü & Giriş/Çıkış",
        "kisayollar": {
            "KLASIK": "F4 Ekstre • F8 PDF • İptal/Sil",
            "LOGO_TIGER": "F9 Hareketler • F10 Malzeme Seç",
            "MIKRO": "012100 • Alt+E Ekstre Al",
        },
    },
    "stok_maliyet": {
        "klasik_ad": "Maliyet ve Kâr Analizi",
        "logo_grup": "Malzeme Yönetimi",
        "logo_ad": "Maliyet Analizi & Kârlılık (FIFO/AOF) (013100)",
        "mikro_grup": "01 • Stok Yönetimi",
        "mikro_kod": "013100",
        "mikro_ad": "013100 • Envanter Maliyet & Brüt Kâr Analizi",
        "kisayollar": {
            "KLASIK": "Maliyet Hesapla • Kâr Marjı",
            "LOGO_TIGER": "F9 Maliyet Dağıtım Fişi",
            "MIKRO": "013100 • Alt+H Hesapla",
        },
    },
    "stok_transfer": {
        "klasik_ad": "Depolar Arası Transfer",
        "logo_grup": "Malzeme Yönetimi",
        "logo_ad": "Ambar Transfer Fişleri (014100)",
        "mikro_grup": "01 • Stok Yönetimi",
        "mikro_kod": "014100",
        "mikro_ad": "014100 • Depolar Arası Sevk & Transfer Fişi",
        "kisayollar": {
            "KLASIK": "F2 Transfer Kaydet • Çift Yönlü Stok",
            "LOGO_TIGER": "Ins Ambar Fişi Ekle",
            "MIKRO": "014100 • Alt+K Transfer Kaydet",
        },
    },
    "stok_sayim": {
        "klasik_ad": "Stok Sayım Fişleri",
        "logo_grup": "Malzeme Yönetimi",
        "logo_ad": "Sayım Fazlası / Eksiği Fişleri (015100)",
        "mikro_grup": "01 • Stok Yönetimi",
        "mikro_kod": "015100",
        "mikro_ad": "015100 • Depo Sayım Fişi & Envanter Eşitleme",
        "kisayollar": {
            "KLASIK": "F2 Sayım Kaydet • Fark Hesapla",
            "LOGO_TIGER": "F9 Sayım Girişi & Fark Fişi",
            "MIKRO": "015100 • Alt+S Sayım Kaydet",
        },
    },
    "stok_depolar": {
        "klasik_ad": "Depo / Ambar Yönetimi",
        "logo_grup": "Malzeme Yönetimi",
        "logo_ad": "Ambar (Depo) Tanımları (016100)",
        "mikro_grup": "01 • Stok Yönetimi",
        "mikro_kod": "016100",
        "mikro_ad": "016100 • Depo Tanımları & Lokasyon Dağılımı",
        "kisayollar": {
            "KLASIK": "Yeni Depo • Envanter Dağılımı",
            "LOGO_TIGER": "Ins Ambar Tanımı",
            "MIKRO": "016100 • Alt+K Kaydet",
        },
    },
    "fatura": {
        "klasik_ad": "Fatura",
        "logo_grup": "Satış & Satınalma",
        "logo_ad": "Satınalma / Satış Faturaları",
        "mikro_grup": "06 • Fatura & İrsaliye",
        "mikro_kod": "061100",
        "mikro_ad": "061100 • Alış / Satış Faturası",
        "kisayollar": {
            "KLASIK": "F2 Kaydet • F3 Yeni Fatura • Ctrl+Enter Satır",
            "LOGO_TIGER": "Ins Fatura Ekle • F2 Kaydet • F9 Muhasebeleştir",
            "MIKRO": "061100 • Alt+S Kaydet • F10 Cari/Stok Seç",
        },
    },
    "irsaliye": {
        "klasik_ad": "İrsaliye",
        "logo_grup": "Satış & Satınalma",
        "logo_ad": "Malzeme / Satış İrsaliyeleri",
        "mikro_grup": "06 • Fatura & İrsaliye",
        "mikro_kod": "062100",
        "mikro_ad": "062100 • Sevk / Alış İrsaliyesi",
        "kisayollar": {
            "KLASIK": "F2 Kaydet • Faturalandır",
            "LOGO_TIGER": "Ins İrsaliye • F9 Faturala",
            "MIKRO": "062100 • Alt+S Kaydet • Ctrl+F Faturala",
        },
    },
    "kasa": {
        "klasik_ad": "Kasa İşlemleri",
        "logo_grup": "Ana Kayıtlar & Finans",
        "logo_ad": "Kasalar & Kasa İşlemleri",
        "mikro_grup": "03 • Finans & Kasa/Banka",
        "mikro_kod": "031100",
        "mikro_ad": "031100 • Kasa Tahsilat / Tediye Fişi",
        "kisayollar": {
            "KLASIK": "F3 Tahsilat • F4 Tediye",
            "LOGO_TIGER": "Ins Kasa İşlemi • F9 Bağlı Fişler",
            "MIKRO": "031100 • Alt+K Kaydet • F10 Kasa Rehber",
        },
    },
    "banka": {
        "klasik_ad": "Banka İşlemleri",
        "logo_grup": "Ana Kayıtlar & Finans",
        "logo_ad": "Bankalar & Banka Fişleri",
        "mikro_grup": "03 • Finans & Kasa/Banka",
        "mikro_kod": "032100",
        "mikro_ad": "032100 • Banka Havale / EFT / Ekstre",
        "kisayollar": {
            "KLASIK": "F3 Havale/EFT • POS Çözüm",
            "LOGO_TIGER": "Ins Banka Fişi • F9 Hesap Özeti",
            "MIKRO": "032100 • Alt+K Kaydet • F10 Banka Rehber",
        },
    },
    "cek_senet": {
        "klasik_ad": "Çek / Senet",
        "logo_grup": "Ana Kayıtlar & Finans",
        "logo_ad": "Çek ve Senet Bordroları",
        "mikro_grup": "03 • Finans & Kasa/Banka",
        "mikro_kod": "033100",
        "mikro_ad": "033100 • Çek / Senet Giriş & Ciro Bordrosu",
        "kisayollar": {
            "KLASIK": "F3 Bordro • Durum Güncelle",
            "LOGO_TIGER": "Ins Bordro Ekle • F9 Statü Değiştir",
            "MIKRO": "033100 • Alt+K Bordro Kaydet",
        },
    },
    "gelir_gider": {
        "klasik_ad": "Gelir / Gider",
        "logo_grup": "Ana Kayıtlar & Finans",
        "logo_ad": "Masraf Merkezleri & Gelir/Gider",
        "mikro_grup": "03 • Finans & Kasa/Banka",
        "mikro_kod": "034100",
        "mikro_ad": "034100 • Masraf / Hizmet Fişleri",
        "kisayollar": {
            "KLASIK": "F3 Yeni Kayıt",
            "LOGO_TIGER": "Ins Masraf Kaydı",
            "MIKRO": "034100 • Alt+K Kaydet",
        },
    },
    "gider_pusulasi": {
        "klasik_ad": "Gider Pusulası [VUK 234]",
        "logo_grup": "Satış & Satınalma",
        "logo_ad": "Gider Pusulaları",
        "mikro_grup": "06 • Fatura & İrsaliye",
        "mikro_kod": "064100",
        "mikro_ad": "064100 • Gider Pusulası Girişi",
        "kisayollar": {
            "KLASIK": "F2 Kaydet • Stopaj Hesapla",
            "LOGO_TIGER": "Ins Gider Pusulası • F2 Kaydet",
            "MIKRO": "064100 • Alt+K Kaydet",
        },
    },
    "mustahsil": {
        "klasik_ad": "Müstahsil Makbuzu [VUK 235]",
        "logo_grup": "Satış & Satınalma",
        "logo_ad": "Müstahsil Makbuzları",
        "mikro_grup": "06 • Fatura & İrsaliye",
        "mikro_kod": "065100",
        "mikro_ad": "065100 • Müstahsil Makbuzu Girişi",
        "kisayollar": {
            "KLASIK": "F2 Kaydet • Stopaj & Bağkur Hesapla",
            "LOGO_TIGER": "Ins Müstahsil Makbuzu • F2 Kaydet",
            "MIKRO": "065100 • Alt+K Kaydet",
        },
    },
    "isletme_defteri": {
        "klasik_ad": "İşletme Defteri (DBS)",
        "logo_grup": "Muhasebe & Defterler",
        "logo_ad": "İşletme Defteri (Gelir/Gider)",
        "mikro_grup": "08 • Genel & İşletme Muhasebesi",
        "mikro_kod": "085100",
        "mikro_ad": "085100 • İşletme Defteri (DBS)",
        "kisayollar": {
            "KLASIK": "↓ Alt Satıra Kopyala • F2 Kaydet",
            "LOGO_TIGER": "Ins Satır • ↓ Satır Çoğalt • F2 Kaydet",
            "MIKRO": "085100 • ↓ Üst Satırı Taşı • Alt+S Kaydet",
        },
    },
    "genel_muhasebe": {
        "klasik_ad": "Genel Muhasebe",
        "logo_grup": "Muhasebe & Defterler",
        "logo_ad": "Muhasebe Fişleri & Hesap Planı",
        "mikro_grup": "08 • Genel & İşletme Muhasebesi",
        "mikro_kod": "081000",
        "mikro_ad": "081000 • Muhasebe Fiş Girişi & Mali Tablolar",
        "kisayollar": {
            "KLASIK": "F2 Kaydet • F5 KDV Ayır • F6 Alış/Satış KDV • F8 Üstad Fiş",
            "LOGO_TIGER": "Ins Fiş • F2 Kaydet • F9 KDV/Hesap Dağıt • F10 TDHP",
            "MIKRO": "081000 • Alt+S Kaydet • F5/F6 KDV Ayrıştır • F10 Hesap Rehberi",
        },
    },
    "demirbas": {
        "klasik_ad": "Sabit Kıymetler (Demirbaş)",
        "logo_grup": "Muhasebe & Defterler",
        "logo_ad": "Sabit Kıymet Yönetimi & Amortisman",
        "mikro_grup": "08 • Genel & İşletme Muhasebesi",
        "mikro_kod": "083100",
        "mikro_ad": "083100 • Demirbaş Kartı & Amortisman Tablosu",
        "kisayollar": {
            "KLASIK": "F3 Demirbaş Ekle • Amortisman Hesapla",
            "LOGO_TIGER": "Ins Sabit Kıymet • F9 Amortisman Tablosu",
            "MIKRO": "083100 • Alt+K Kaydet",
        },
    },
    "personel_bordro": {
        "klasik_ad": "Personel / Bordro",
        "logo_grup": "İnsan Kaynakları & Bordro",
        "logo_ad": "Personel Sicil Kartları (111100)",
        "mikro_grup": "11 • Personel & Bordro",
        "mikro_kod": "111100",
        "mikro_ad": "111100 • Personel Sicil Kartı Tanıtımı",
        "kisayollar": {
            "KLASIK": "F3 Yeni Personel • Özlük Bilgileri",
            "LOGO_TIGER": "Ins Sicil Kartı • F2 Kaydet",
            "MIKRO": "111100 • Alt+K Kaydet • F10 Sicil Rehberi",
        },
    },
    "personel_tahakkuk": {
        "klasik_ad": "Aylık Bordro Tahakkuku",
        "logo_grup": "İnsan Kaynakları & Bordro",
        "logo_ad": "Bordro Hesaplama & Tahakkuk (112100)",
        "mikro_grup": "11 • Personel & Bordro",
        "mikro_kod": "112100",
        "mikro_ad": "112100 • Aylık Ücret Bordrosu & SGK Tahakkuku",
        "kisayollar": {
            "KLASIK": "Bordro Hesapla • Asgari Ücret Vergi İstisnası",
            "LOGO_TIGER": "F9 Puantaj Üret • Bordro Tahakkuku",
            "MIKRO": "112100 • Alt+H Hesapla • Alt+K Kaydet",
        },
    },
    "personel_pusula": {
        "klasik_ad": "Ücret Hesap Pusulası",
        "logo_grup": "İnsan Kaynakları & Bordro",
        "logo_ad": "Maaş Pusulaları & Banka Listesi (113100)",
        "mikro_grup": "11 • Personel & Bordro",
        "mikro_kod": "113100",
        "mikro_ad": "113100 • Ücret Hesap Pusulası & İmzalı Bordro",
        "kisayollar": {
            "KLASIK": "Pusula Yazdır (PDF) • İmzalı Bordro",
            "LOGO_TIGER": "F9 Ücret Zarfı Dökümü",
            "MIKRO": "113100 • Alt+P Pusula Yazdır",
        },
    },
    "personel_tazminat": {
        "klasik_ad": "Kıdem ve İhbar Tazminatı",
        "logo_grup": "İnsan Kaynakları & Bordro",
        "logo_ad": "İşten Çıkış & Tazminat Bordrosu (114100)",
        "mikro_grup": "11 • Personel & Bordro",
        "mikro_kod": "114100",
        "mikro_ad": "114100 • Kıdem & İhbar Tazminatı Hesaplama",
        "kisayollar": {
            "KLASIK": "Tazminat Hesapla • Damga/Gelir Vergisi İstisnası",
            "LOGO_TIGER": "F9 Tazminat Raporu",
            "MIKRO": "114100 • Alt+H Hesapla",
        },
    },
    "personel_puantaj": {
        "klasik_ad": "Puantaj Cetveli & İzin",
        "logo_grup": "İnsan Kaynakları & Bordro",
        "logo_ad": "Aylık Puantaj Cetveli & İzin/Rapor Takibi (115100)",
        "mikro_grup": "11 • Personel & Bordro",
        "mikro_kod": "115100",
        "mikro_ad": "115100 • Aylık Puantaj Cetveli & İzin/Rapor",
        "kisayollar": {
            "KLASIK": "Günlük Puantaj Kodları • Bordroya Aktar",
            "LOGO_TIGER": "Ins Puantaj Kartı • Toplu Kod Girişi",
            "MIKRO": "115100 • Alt+K Puantaj Kaydet",
        },
    },
    "beyannameler": {
        "klasik_ad": "Beyannameler & e-Defter",
        "logo_grup": "Beyanname & e-Dönüşüm",
        "logo_ad": "KDV1 / Muhtasar / Geçici / e-Defter",
        "mikro_grup": "09 • Beyannameler & e-Devlet",
        "mikro_kod": "091100",
        "mikro_ad": "091100 • E-Beyanname & e-Defter Berat",
        "kisayollar": {
            "KLASIK": "F5 Hesapla • XML Oluştur",
            "LOGO_TIGER": "F9 Beyanname Hazırla • XML Aktar",
            "MIKRO": "091100 • Alt+H Hesapla • XML Oluştur",
        },
    },
    "mali_takvim": {
        "klasik_ad": "Mali Takvim (SMMM Ajanda)",
        "logo_grup": "Beyanname & e-Dönüşüm",
        "logo_ad": "Mali Takvim (SMMM Ajandası)",
        "mikro_grup": "09 • Beyannameler & e-Devlet",
        "mikro_kod": "192000",
        "mikro_ad": "192000 • Gelişmiş Muhasebeci Mali Takvimi (SMMM)",
        "kisayollar": {
            "KLASIK": "Görev Ekle • Ctrl+P PDF • Ctrl+E CSV",
            "LOGO_TIGER": "F5 Yenile • Ctrl+P PDF • Ctrl+E CSV",
            "MIKRO": "192000 • Ctrl+P PDF • Ctrl+E CSV",
        },
    },
    "donem_sonu": {
        "klasik_ad": "Dönem Sonu 7/A & 690 Kapanış",
        "logo_grup": "Muhasebe & Defterler",
        "logo_ad": "Dönem Sonu 7/A Yansıtma & Kapanış",
        "mikro_grup": "08 • Genel & İşletme Muhasebesi",
        "mikro_kod": "088000",
        "mikro_ad": "088000 • Dönem Sonu 7/A & 690 Kapatma",
        "kisayollar": {
            "KLASIK": "Yansıtma • 690 • Kapanış Fişi",
            "LOGO_TIGER": "F5 Yenile • Ctrl+P PDF • Ctrl+E CSV",
            "MIKRO": "088000 • Ctrl+P PDF • Ctrl+E CSV",
        },
    },
    "veri_aktarim": {
        "klasik_ad": "Toplu Excel/CSV Veri Aktarım",
        "logo_grup": "Sistem & Tanımlar",
        "logo_ad": "Toplu Excel/CSV Veri Aktarım & Açılış",
        "mikro_grup": "99 • Sistem & Kuruluş Ayarları",
        "mikro_kod": "502100",
        "mikro_ad": "502100 • Toplu Excel/CSV Veri Aktarım",
        "kisayollar": {
            "KLASIK": "Şablon İndir • CSV Yükle • Aktar",
            "LOGO_TIGER": "Şablon CSV • Toplu Aktarım",
            "MIKRO": "502100 • Toplu CSV Aktarım",
        },
    },
    "finans_analiz": {
        "klasik_ad": "Cari Yaşlandırma, Mutabakat & Kur",
        "logo_grup": "Finans & Hazine",
        "logo_ad": "Cari Yaşlandırma, Mutabakat & Kur Değerleme",
        "mikro_grup": "07 • Kasa & Çek/Senet",
        "mikro_kod": "044100",
        "mikro_ad": "044100 • Yaşlandırma, Mutabakat & Kur",
        "kisayollar": {
            "KLASIK": "0-90+ Yaşlandırma • Mutabakat PDF • 646/656",
            "LOGO_TIGER": "F5 Yenile • Ctrl+P PDF • Mutabakat",
            "MIKRO": "044100 • Ctrl+P PDF • 646/656 Fişi",
        },
    },
    "uretim_proje": {
        "klasik_ad": "Üretim / Reçete (BOM) & Proje",
        "logo_grup": "Stok & Üretim",
        "logo_ad": "Üretim / Reçete (BOM) & Proje Kârlılığı",
        "mikro_grup": "01 • Stok Yönetimi",
        "mikro_kod": "021100",
        "mikro_ad": "021100 • Üretim / BOM & Proje Kârlılığı",
        "kisayollar": {
            "KLASIK": "BOM Ekle • Üretim Emri • 150→152",
            "LOGO_TIGER": "F5 Yenile • Ctrl+P PDF • 150→152",
            "MIKRO": "021100 • Ctrl+P PDF • Üretim Emri",
        },
    },
    "gib_ebelge": {
        "klasik_ad": "GİB e-Belge / e-Arşiv",
        "logo_grup": "Beyanname & e-Dönüşüm",
        "logo_ad": "e-Fatura / e-Arşiv / e-İrsaliye",
        "mikro_grup": "09 • Beyannameler & e-Devlet",
        "mikro_kod": "092100",
        "mikro_ad": "092100 • e-Fatura & e-Arşiv Portalı",
        "kisayollar": {
            "KLASIK": "UBL-TR Oluştur • GİB Gönder",
            "LOGO_TIGER": "F9 e-Belge Gönder / Sorgula",
            "MIKRO": "092100 • Alt+G e-Fatura Gönder",
        },
    },
    "smm": {
        "klasik_ad": "Serbest Meslek Makbuzu",
        "logo_grup": "Satış & Satınalma",
        "logo_ad": "e-SMM / Serbest Meslek Makbuzları",
        "mikro_grup": "06 • Fatura & İrsaliye",
        "mikro_kod": "064100",
        "mikro_ad": "064100 • Serbest Meslek Makbuzu (Stopaj/KDV)",
        "kisayollar": {
            "KLASIK": "Brüt/Net Hesapla • F2 Kaydet",
            "LOGO_TIGER": "Ins e-SMM • F2 Kaydet",
            "MIKRO": "064100 • Alt+S Kaydet",
        },
    },
    "kira_entegrasyonu": {
        "klasik_ad": "Kira & Muhtasar Entegrasyonu",
        "logo_grup": "Beyanname & e-Dönüşüm",
        "logo_ad": "Kira Tahakkuk & Stopaj Entegrasyonu",
        "mikro_grup": "09 • Beyannameler & e-Devlet",
        "mikro_kod": "094100",
        "mikro_ad": "094100 • Kira Stopaj & Muhtasar Aktarımı",
        "kisayollar": {
            "KLASIK": "Kira Tahakkuk • Muhtasar Aktar",
            "LOGO_TIGER": "F9 Kira Tahakkuk & Muhasebeleştir",
            "MIKRO": "094100 • Alt+K Tahakkuk",
        },
    },
    "firma_bilgileri": {
        "klasik_ad": "Firma & Dönem Ayarları",
        "logo_grup": "Sistem & Tanımlar",
        "logo_ad": "Firma Tanımları & Çalışma Dönemleri",
        "mikro_grup": "99 • Sistem & Kuruluş Ayarları",
        "mikro_kod": "991100",
        "mikro_ad": "991100 • Firma Kuruluş & Mali Yıl Parametreleri",
        "kisayollar": {
            "KLASIK": "Firma Bilgisi Kaydet • Yedekle",
            "LOGO_TIGER": "F2 Parametre Kaydet • Dönem Kapat",
            "MIKRO": "991100 • Alt+K Kaydet",
        },
    },
    "genel_raporlar": {
        "klasik_ad": "Genel Raporlar & Analiz",
        "logo_grup": "Raporlar & Analiz",
        "logo_ad": "Yönetim & Karşılaştırmalı Mali Raporlar",
        "mikro_grup": "08 • Genel & İşletme Muhasebesi",
        "mikro_kod": "089100",
        "mikro_ad": "089100 • Mali Analiz & Yönetim Raporları",
        "kisayollar": {
            "KLASIK": "Rapor Oluştur • CSV / PDF",
            "LOGO_TIGER": "F9 Rapor Al • Excel / PDF",
            "MIKRO": "089100 • Alt+R Raporla",
        },
    },
    "mizan_mali": {
        "klasik_ad": "Mizan & Mali Tablolar",
        "logo_grup": "Muhasebe & Defterler",
        "logo_ad": "Mizan, Bilanço, Gelir Tablosu & Dipnotlar",
        "mikro_grup": "08 • Genel & İşletme Muhasebesi",
        "mikro_kod": "082100",
        "mikro_ad": "082100 • Mizan & Finansal Tablolar Analizi",
        "kisayollar": {
            "KLASIK": "Mizan Al • Bilanço / Gelir Tablosu",
            "LOGO_TIGER": "F9 Mali Tablo & Rasyo Analizi",
            "MIKRO": "082100 • Alt+R Tablo Al",
        },
    },
    "edonusum_sim": {
        "klasik_ad": "e-Dönüşüm Portal Simülatörü",
        "logo_grup": "Beyanname & e-Dönüşüm",
        "logo_ad": "e-Dönüşüm & GİB Portal Simülatörü",
        "mikro_grup": "09 • Beyannameler & e-Devlet",
        "mikro_kod": "093100",
        "mikro_ad": "093100 • e-Dönüşüm Test & Portal Simülasyonu",
        "kisayollar": {
            "KLASIK": "Portal Aç • Simülasyon",
            "LOGO_TIGER": "F9 Portal Simülasyonu",
            "MIKRO": "093100 • Alt+P Simülasyon",
        },
    },
    "sinav_firmasi": {
        "klasik_ad": "Eğitim & Sınav Modu",
        "logo_grup": "Sistem & Tanımlar",
        "logo_ad": "Eğitim, Sınav Firması & Rubrik Değerleme",
        "mikro_grup": "99 • Sistem & Kuruluş Ayarları",
        "mikro_kod": "999100",
        "mikro_ad": "999100 • Sınav Firması & Değerlendirme",
        "kisayollar": {
            "KLASIK": "Sınav Firması Aç • Rubrik",
            "LOGO_TIGER": "F9 Sınav Değerleme",
            "MIKRO": "999100 • Sınav Modu",
        },
    },
}


def get_mikro_grouped_menu() -> dict[str, list[tuple[str, str, str]]]:
    """Mikro masaüstü görünümü için grup bazlı (mikro_kod, modul_key, baslik) listesi."""
    gruplar: dict[str, list[tuple[str, str, str]]] = {}
    for key, meta in MODULE_PROFILE_META.items():
        grp = str(meta["mikro_grup"])
        gruplar.setdefault(grp, []).append((str(meta["mikro_kod"]), key, str(meta["mikro_ad"])))
    for grp in gruplar:
        gruplar[grp].sort(key=lambda x: x[0])
    return dict(sorted(gruplar.items(), key=lambda kv: kv[0]))


def normalize_profile_code(profil_kodu: str | None) -> str:
    """Geçersiz veya boş profil kodunu güvenli biçimde KLASIK'e çevirir."""
    kod = (profil_kodu or "KLASIK").strip().upper()
    return kod if kod in ERP_PROFILES else "KLASIK"


def get_profile_info(profil_kodu: str | None) -> dict[str, str]:
    """Profil koduna ait metadata sözlüğünü döndürür."""
    return ERP_PROFILES[normalize_profile_code(profil_kodu)]


def get_module_display_title(modul_key: str, profil_kodu: str | None, fallback: str = "") -> str:
    """Modül anahtarının aktif ERP profilindeki ekran/sekme başlığını verir."""
    profil = normalize_profile_code(profil_kodu)
    meta = MODULE_PROFILE_META.get(modul_key)
    if not meta:
        return fallback or modul_key
    if profil == "LOGO_TIGER":
        return str(meta.get("logo_ad") or fallback or modul_key)
    if profil == "MIKRO":
        return str(meta.get("mikro_ad") or fallback or modul_key)
    return str(meta.get("klasik_ad") or fallback or modul_key)


def find_module_by_mikro_code(query: str) -> str | None:
    """Kullanıcının girdiği Mikro menü kodu veya anahtar kelimeyle modül bulur."""
    q = (query or "").strip().lower()
    if not q:
        return None
    # Önce tam Mikro kodu eşleşmesi
    for key, meta in MODULE_PROFILE_META.items():
        if meta["mikro_kod"].lower() == q:
            return key
    # Kısmi kod veya ad eşleşmesi
    for key, meta in MODULE_PROFILE_META.items():
        if (
            q in meta["mikro_kod"].lower()
            or q in meta["mikro_ad"].lower()
            or q in meta["klasik_ad"].lower()
            or q in meta["logo_ad"].lower()
        ):
            return key
    return None


def get_logo_tree_structure() -> dict[str, list[tuple[str, str]]]:
    """Logo Tiger sol ağaç menüsü için gruplanmış (modul_key, baslik) listesi."""
    gruplar: dict[str, list[tuple[str, str]]] = {}
    for key, meta in MODULE_PROFILE_META.items():
        grp = str(meta["logo_grup"])
        gruplar.setdefault(grp, []).append((key, str(meta["logo_ad"])))
    return gruplar


def get_mikro_menu_list() -> list[tuple[str, str, str]]:
    """Mikro koduna göre sıralı (mikro_kod, modul_key, mikro_ad) listesi."""
    items = [
        (str(meta["mikro_kod"]), key, str(meta["mikro_ad"]))
        for key, meta in MODULE_PROFILE_META.items()
    ]
    items.sort(key=lambda x: x[0])
    return items


def get_shortcut_comparison() -> list[dict[str, str]]:
    """Öğrenciler için Klasik / Logo Tiger / Mikro kısayol karşılaştırma tablosu."""
    return [
        {
            "islem": "Yeni Kart / Satır Ekleme",
            "klasik": "F3 / Yeni Butonu",
            "logo": "Insert (Ins)",
            "mikro": "Menü Kodu + Enter / F4",
        },
        {
            "islem": "Fiş / Kart Kaydetme",
            "klasik": "F2 / Kaydet",
            "logo": "F2",
            "mikro": "Alt + S / Alt + K",
        },
        {
            "islem": "Rehber / Liste Penceresi (Cari, Stok, Hesap)",
            "klasik": "F10 / ... Seç",
            "logo": "F10",
            "mikro": "F10",
        },
        {
            "islem": "Bağlı İşlemler / Sağ Tık Menüsü",
            "klasik": "F4 / Bağlı Butonlar",
            "logo": "F9",
            "mikro": "Ctrl + Sağ Tık / Alt Menü",
        },
        {
            "islem": "Satırda KDV Ayrıştırma (Alış / Satış)",
            "klasik": "F5 / F6 / F7 (Genel Muhasebe)",
            "logo": "F9 → KDV Ayır",
            "mikro": "F5 / F6 (Satır İçi KDV)",
        },
        {
            "islem": "Modüle Doğrudan Erişim",
            "klasik": "Üst Sekmeler & Şerit",
            "logo": "Sol Ağaç (Ana Kayıtlar / Hareketler)",
            "mikro": "6 Haneli Kod (011100, 061100, 081000)",
        },
    ]
