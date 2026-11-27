"""SQLite veritabanı tablo şeması."""

import sqlite3

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS firmalar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kisa_kod TEXT NOT NULL UNIQUE,
    unvan TEXT NOT NULL,
    donem_yili INTEGER NOT NULL DEFAULT 2026,
    defter_turu TEXT NOT NULL DEFAULT 'BILANCO', -- BILANCO, ISLETME, SERBEST
    vergi_dairesi TEXT DEFAULT '',
    vergi_no TEXT DEFAULT '',
    tc_kimlik_no TEXT DEFAULT '',
    mersis_no TEXT DEFAULT '',
    sgk_sicil_no TEXT DEFAULT '',
    adres TEXT DEFAULT '',
    il TEXT DEFAULT '',
    ilce TEXT DEFAULT '',
    telefon TEXT DEFAULT '',
    eposta TEXT DEFAULT '',
    faaliyet_kodu TEXT DEFAULT '',
    donem_basi_emtia REAL NOT NULL DEFAULT 0.0,
    donem_sonu_emtia REAL NOT NULL DEFAULT 0.0,
    mukellef_turu TEXT DEFAULT 'TUZEL',
    sirket_turu TEXT DEFAULT 'LIMITED',
    ticaret_sicil_mudurlugu TEXT DEFAULT '',
    ticaret_sicil_no TEXT DEFAULT '',
    kurulus_tarihi TEXT DEFAULT '',
    sermaye REAL NOT NULL DEFAULT 0.0,
    nace_kodu TEXT DEFAULT '',
    faaliyet_adi TEXT DEFAULT '',
    vergi_dairesi_kodu TEXT DEFAULT '',
    kep_adresi TEXT DEFAULT '',
    web_sitesi TEXT DEFAULT '',
    faks TEXT DEFAULT '',
    posta_kodu TEXT DEFAULT '',
    ulke TEXT DEFAULT 'TÜRKİYE',
    donem_baslangic TEXT DEFAULT '2026-01-01',
    donem_bitis TEXT DEFAULT '2026-12-31',
    kdv_donemi TEXT DEFAULT 'AYLIK',
    gecici_vergi_tabi INTEGER NOT NULL DEFAULT 1,
    muhtasar_donemi TEXT DEFAULT 'AYLIK',
    e_defter_mukellefi INTEGER NOT NULL DEFAULT 0,
    e_defter_baslangic TEXT DEFAULT '',
    varsayilan_kdv_orani REAL NOT NULL DEFAULT 20.0,
    varsayilan_para_birimi TEXT DEFAULT 'TRY',
    stok_degerleme_yontemi TEXT DEFAULT 'AGIRLIKLI_ORTALAMA',
    sgk_unite_kodu TEXT DEFAULT '',
    sgk_isyeri_sira_no TEXT DEFAULT '',
    sgk_il_kodu TEXT DEFAULT '',
    sgk_ilce_kodu TEXT DEFAULT '',
    sgk_kontrol_no TEXT DEFAULT '',
    sgk_araci_kodu TEXT DEFAULT '000',
    sgk_tehlike_sinifi TEXT DEFAULT 'AZ_TEHLIKELI',
    sgk_iskolu_kodu TEXT DEFAULT '',
    iskur_no TEXT DEFAULT '',
    calisma_bakanligi_no TEXT DEFAULT '',
    efatura_mukellefi INTEGER NOT NULL DEFAULT 0,
    efatura_senaryo TEXT DEFAULT 'TICARIFATURA',
    efatura_onek TEXT DEFAULT 'ZRV',
    earsiv_onek TEXT DEFAULT 'EAR',
    eirsaliye_mukellefi INTEGER NOT NULL DEFAULT 0,
    eirsaliye_onek TEXT DEFAULT 'IRS',
    esmm_onek TEXT DEFAULT 'SMM',
    gib_kullanici_kodu TEXT DEFAULT '',
    ozel_entegrator TEXT DEFAULT 'PARDUS e-BELGE',
    yetkili_ad_soyad TEXT DEFAULT '',
    yetkili_tc TEXT DEFAULT '',
    yetkili_unvan TEXT DEFAULT '',
    yetkili_tel TEXT DEFAULT '',
    smmm_ad_soyad TEXT DEFAULT '',
    smmm_tc_vkn TEXT DEFAULT '',
    smmm_oda_sicil_no TEXT DEFAULT '',
    smmm_ruhsat_no TEXT DEFAULT '',
    smmm_sozlesme_no TEXT DEFAULT '',
    smmm_sozlesme_tarihi TEXT DEFAULT '',
    smmm_tel TEXT DEFAULT '',
    smmm_eposta TEXT DEFAULT '',
    banka_adi TEXT DEFAULT '',
    banka_sube TEXT DEFAULT '',
    iban TEXT DEFAULT '',
    notlar TEXT DEFAULT '',
    olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS hesap_plani (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kod TEXT NOT NULL,
    ad TEXT NOT NULL,
    ust_kod TEXT DEFAULT '',
    tip TEXT NOT NULL DEFAULT 'AKTIF', -- AKTIF, PASIF, GELIR, GIDER, MALIYET, NAZIM
    detay INTEGER NOT NULL DEFAULT 1,  -- 0: Ana Hesap, 1: Alt Hesap (Sarı satır - fiş girilebilir)
    kdv_orani REAL NOT NULL DEFAULT 0.0,
    para_birimi TEXT NOT NULL DEFAULT 'TRY',
    UNIQUE(firma_id, kod)
);

CREATE TABLE IF NOT EXISTS muhasebe_fisleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    fis_no INTEGER NOT NULL,
    yevmiye_no INTEGER NOT NULL DEFAULT 0,
    fis_turu TEXT NOT NULL DEFAULT 'MAHSUP', -- MAHSUP, TAHSIL, TEDIYE, ACILIS, KAPANIS
    tarih TEXT NOT NULL, -- YYYY-MM-DD
    aciklama TEXT DEFAULT '',
    kaynak_modul TEXT DEFAULT 'MUHASEBE', -- MUHASEBE, FATURA, KASA, BANKA, CEKSENET, BORDRO, DEMIRBAS, CARI
    kaynak_id INTEGER DEFAULT NULL,
    toplam_borc REAL NOT NULL DEFAULT 0.0,
    toplam_alacak REAL NOT NULL DEFAULT 0.0,
    olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(firma_id, fis_no)
);

CREATE TABLE IF NOT EXISTS muhasebe_fis_satirlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fis_id INTEGER NOT NULL REFERENCES muhasebe_fisleri(id) ON DELETE CASCADE,
    sira_no INTEGER NOT NULL,
    hesap_kodu TEXT NOT NULL,
    hesap_adi TEXT NOT NULL,
    evrak_tarihi TEXT DEFAULT '',
    evrak_no TEXT DEFAULT '',
    belge_turu TEXT DEFAULT 'FT',
    aciklama TEXT DEFAULT '',
    borc REAL NOT NULL DEFAULT 0.0,
    alacak REAL NOT NULL DEFAULT 0.0,
    kdv_orani REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS isletme_kodlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kod TEXT NOT NULL,
    ad TEXT NOT NULL,
    sayfa_turu TEXT NOT NULL, -- GIDER, GELIR
    alt_tur TEXT NOT NULL,    -- MAL_ALIS, GIDER, SABIT_KIYMET, MAL_SATIS, HIZMET_GELIR, DIGER_GELIR
    kdv_orani REAL NOT NULL DEFAULT 20.0,
    UNIQUE(firma_id, kod, sayfa_turu)
);

CREATE TABLE IF NOT EXISTS isletme_kayitlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    sayfa_turu TEXT NOT NULL, -- GIDER, GELIR
    sira_no INTEGER NOT NULL,
    kayit_tarihi TEXT NOT NULL,
    belge_tarihi TEXT NOT NULL,
    belge_no TEXT DEFAULT '',
    belge_turu TEXT DEFAULT 'FT',
    islem_kodu TEXT DEFAULT '',
    hesap_kodu TEXT DEFAULT '',
    alt_tur TEXT NOT NULL DEFAULT 'GIDER',
    cari_unvan TEXT DEFAULT '',
    vergi_no TEXT DEFAULT '',
    aciklama TEXT DEFAULT '',
    kdv_orani REAL NOT NULL DEFAULT 20.0,
    matrah_tutar REAL NOT NULL DEFAULT 0.0, -- KDV Hariç Emtia / Gider / Hasılat
    kdv_tutar REAL NOT NULL DEFAULT 0.0,
    toplam_tutar REAL NOT NULL DEFAULT 0.0,
    stok_kodu TEXT DEFAULT '',
    miktar REAL NOT NULL DEFAULT 0.0,
    kaynak_modul TEXT DEFAULT 'ISLETME',
    kaynak_id INTEGER DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS cari_kartlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kod TEXT NOT NULL,
    unvan TEXT NOT NULL,
    kisa_ad TEXT DEFAULT '',
    cari_tipi TEXT NOT NULL DEFAULT 'ALICI_SATICI', -- ALICI, SATICI, ALICI_SATICI, PERSONEL, PLASIYER
    mukellef_turu TEXT DEFAULT 'TUZEL', -- TUZEL, GERCEK, SAHIS, YURTDISI
    vergi_dairesi TEXT DEFAULT '',
    vergi_no TEXT DEFAULT '',
    grup_kodu TEXT DEFAULT '',
    ozel_kod TEXT DEFAULT '',
    efatura_senaryo TEXT DEFAULT 'EARSIV',
    efatura_pk TEXT DEFAULT '',
    aktif INTEGER NOT NULL DEFAULT 1,
    yetkili TEXT DEFAULT '',
    telefon TEXT DEFAULT '',
    telefon2 TEXT DEFAULT '',
    faks TEXT DEFAULT '',
    eposta TEXT DEFAULT '',
    web_sitesi TEXT DEFAULT '',
    adres TEXT DEFAULT '',
    ilce TEXT DEFAULT '',
    il TEXT DEFAULT '',
    ulke TEXT DEFAULT 'TÜRKİYE',
    posta_kodu TEXT DEFAULT '',
    sevk_adresi TEXT DEFAULT '',
    para_birimi TEXT DEFAULT 'TRY',
    risk_limiti REAL NOT NULL DEFAULT 0.0,
    vade_gun INTEGER NOT NULL DEFAULT 0,
    iskonto_orani REAL NOT NULL DEFAULT 0.0,
    faiz_orani REAL NOT NULL DEFAULT 0.0,
    fiyat_grubu TEXT DEFAULT '1',
    odeme_sekli TEXT DEFAULT 'ACIK_HESAP',
    banka_adi TEXT DEFAULT '',
    banka_sube TEXT DEFAULT '',
    iban TEXT DEFAULT '',
    muhasebe_kodu TEXT DEFAULT '120.01',
    satici_kodu TEXT DEFAULT '',
    ticaret_sicil_no TEXT DEFAULT '',
    mersis_no TEXT DEFAULT '',
    notlar TEXT DEFAULT '',
    UNIQUE(firma_id, kod)
);

CREATE TABLE IF NOT EXISTS cari_hareketler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    cari_id INTEGER NOT NULL REFERENCES cari_kartlar(id) ON DELETE CASCADE,
    tarih TEXT NOT NULL,
    vade_tarihi TEXT DEFAULT '',
    evrak_no TEXT DEFAULT '',
    islem_turu TEXT NOT NULL, -- DEVIR, FATURA, TAHSILAT, ODEME, DEKONT, CEK_SENET
    aciklama TEXT DEFAULT '',
    borc REAL NOT NULL DEFAULT 0.0,
    alacak REAL NOT NULL DEFAULT 0.0,
    kaynak_modul TEXT DEFAULT 'CARI',
    kaynak_id INTEGER DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS stok_kartlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kod TEXT NOT NULL,
    ad TEXT NOT NULL,
    barkod TEXT DEFAULT '',
    birim TEXT NOT NULL DEFAULT 'Adet',
    birim_2 TEXT DEFAULT '',
    birim_2_katsayi REAL NOT NULL DEFAULT 1.0,
    birim_2_islem TEXT DEFAULT '*', -- '*' (çarpı) veya '/' (bölü)
    birim_3 TEXT DEFAULT '',
    birim_3_katsayi REAL NOT NULL DEFAULT 1.0,
    birim_3_islem TEXT DEFAULT '*', -- '*' veya '/'
    satis_birimi_no INTEGER NOT NULL DEFAULT 1, -- 1, 2, 3
    alis_birimi_no INTEGER NOT NULL DEFAULT 1, -- 1, 2, 3
    alis_fiyati REAL NOT NULL DEFAULT 0.0,
    satis_fiyati REAL NOT NULL DEFAULT 0.0,
    kdv_orani REAL NOT NULL DEFAULT 20.0,
    kritik_miktar REAL NOT NULL DEFAULT 5.0,
    depo TEXT DEFAULT 'Merkez Depo',
    alis_muh_kodu TEXT DEFAULT '153.20',
    satis_muh_kodu TEXT DEFAULT '600.20',
    seri_no_kullan INTEGER NOT NULL DEFAULT 0,
    UNIQUE(firma_id, kod)
);

CREATE TABLE IF NOT EXISTS stok_hareketleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    stok_id INTEGER NOT NULL REFERENCES stok_kartlari(id) ON DELETE CASCADE,
    depo_kodu TEXT DEFAULT 'MERKEZ',
    tarih TEXT NOT NULL,
    evrak_no TEXT DEFAULT '',
    islem_turu TEXT NOT NULL, -- GIRIS, CIKIS, DEVIR, IADE_GIRIS, IADE_CIKIS, TRANSFER_GIRIS, TRANSFER_CIKIS, SAYIM_FAZLA, SAYIM_EKSIK, FIRE
    aciklama TEXT DEFAULT '',
    giris_miktar REAL NOT NULL DEFAULT 0.0,
    cikis_miktar REAL NOT NULL DEFAULT 0.0,
    birim_fiyat REAL NOT NULL DEFAULT 0.0,
    toplam_tutar REAL NOT NULL DEFAULT 0.0,
    kaynak_modul TEXT DEFAULT 'STOK',
    kaynak_id INTEGER DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS faturalar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    fatura_no TEXT NOT NULL,
    fatura_turu TEXT NOT NULL, -- SATIS, ALIS, SATIS_IADE, ALIS_IADE
    senaryo TEXT NOT NULL DEFAULT 'TICARIFATURA', -- EARSIV, TEMELFATURA, TICARIFATURA, KAGIT
    tarih TEXT NOT NULL,
    vade_tarihi TEXT DEFAULT '',
    cari_id INTEGER NOT NULL REFERENCES cari_kartlar(id) ON DELETE RESTRICT,
    satici_kodu TEXT DEFAULT '',
    depo_kodu TEXT DEFAULT 'MERKEZ',
    odeme_tipi TEXT NOT NULL DEFAULT 'ACIK', -- ACIK (Cari), KASA, BANKA
    kasa_id INTEGER DEFAULT NULL,
    banka_id INTEGER DEFAULT NULL,
    aciklama TEXT DEFAULT '',
    ara_toplam REAL NOT NULL DEFAULT 0.0,
    iskonto_toplam REAL NOT NULL DEFAULT 0.0,
    kdv_toplam REAL NOT NULL DEFAULT 0.0,
    genel_toplam REAL NOT NULL DEFAULT 0.0,
    entegre_edildi INTEGER NOT NULL DEFAULT 0,
    UNIQUE(firma_id, fatura_no, fatura_turu)
);

CREATE TABLE IF NOT EXISTS fatura_kalemleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fatura_id INTEGER NOT NULL REFERENCES faturalar(id) ON DELETE CASCADE,
    sira_no INTEGER NOT NULL,
    stok_id INTEGER DEFAULT NULL REFERENCES stok_kartlari(id) ON DELETE SET NULL,
    stok_kodu TEXT DEFAULT '',
    stok_adi TEXT NOT NULL,
    miktar REAL NOT NULL DEFAULT 1.0,
    birim TEXT NOT NULL DEFAULT 'Adet',
    birim_fiyat REAL NOT NULL DEFAULT 0.0,
    iskonto_orani REAL NOT NULL DEFAULT 0.0,
    kdv_orani REAL NOT NULL DEFAULT 20.0,
    matrah REAL NOT NULL DEFAULT 0.0,
    kdv_tutari REAL NOT NULL DEFAULT 0.0,
    toplam_tutar REAL NOT NULL DEFAULT 0.0,
    depo_kodu TEXT DEFAULT 'MERKEZ'
);

CREATE TABLE IF NOT EXISTS irsaliye_siparis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    belge_no TEXT NOT NULL,
    belge_kategorisi TEXT NOT NULL, -- SIPARIS_ALINAN, SIPARIS_VERILEN, IRSALIYE_SATIS, IRSALIYE_ALIS, DEPO_TRANSFER, DEPO_SAYIM_FAZLASI, DEPO_SAYIM_EKSIGI
    tarih TEXT NOT NULL,
    cari_id INTEGER DEFAULT NULL REFERENCES cari_kartlar(id) ON DELETE RESTRICT,
    satici_kodu TEXT DEFAULT '',
    depo_kodu TEXT DEFAULT 'MERKEZ',
    hedef_depo_kodu TEXT DEFAULT '',
    aciklama TEXT DEFAULT '',
    ara_toplam REAL NOT NULL DEFAULT 0.0,
    kdv_toplam REAL NOT NULL DEFAULT 0.0,
    genel_toplam REAL NOT NULL DEFAULT 0.0,
    durum TEXT NOT NULL DEFAULT 'BEKLIYOR', -- BEKLIYOR, FATURALANDI, TAMAMLANDI
    fatura_id INTEGER DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS irsaliye_siparis_kalemleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    belge_id INTEGER NOT NULL REFERENCES irsaliye_siparis(id) ON DELETE CASCADE,
    stok_id INTEGER DEFAULT NULL REFERENCES stok_kartlari(id) ON DELETE SET NULL,
    stok_kodu TEXT DEFAULT '',
    stok_adi TEXT NOT NULL,
    miktar REAL NOT NULL DEFAULT 1.0,
    birim TEXT NOT NULL DEFAULT 'Adet',
    birim_fiyat REAL NOT NULL DEFAULT 0.0,
    kdv_orani REAL NOT NULL DEFAULT 20.0,
    toplam_tutar REAL NOT NULL DEFAULT 0.0,
    depo_kodu TEXT DEFAULT 'MERKEZ',
    hedef_depo_kodu TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS kasa_kartlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kod TEXT NOT NULL,
    ad TEXT NOT NULL,
    para_birimi TEXT NOT NULL DEFAULT 'TRY',
    muhasebe_kodu TEXT NOT NULL DEFAULT '100.01',
    UNIQUE(firma_id, kod)
);

CREATE TABLE IF NOT EXISTS kasa_hareketleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kasa_id INTEGER NOT NULL REFERENCES kasa_kartlari(id) ON DELETE CASCADE,
    tarih TEXT NOT NULL,
    makbuz_no TEXT DEFAULT '',
    islem_yonu TEXT NOT NULL, -- GIRIS (Tahsilat), CIKIS (Tediye)
    karsi_tip TEXT NOT NULL DEFAULT 'DIGER', -- CARI, BANKA, GIDER, DIGER
    cari_id INTEGER DEFAULT NULL,
    satici_kodu TEXT DEFAULT '',
    karsi_muh_kodu TEXT DEFAULT '',
    aciklama TEXT DEFAULT '',
    giris REAL NOT NULL DEFAULT 0.0,
    cikis REAL NOT NULL DEFAULT 0.0,
    kaynak_modul TEXT DEFAULT 'KASA',
    kaynak_id INTEGER DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS banka_kartlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kod TEXT NOT NULL,
    banka_adi TEXT NOT NULL,
    sube_adi TEXT DEFAULT '',
    hesap_no TEXT DEFAULT '',
    iban TEXT DEFAULT '',
    para_birimi TEXT NOT NULL DEFAULT 'TRY',
    muhasebe_kodu TEXT NOT NULL DEFAULT '102.01',
    UNIQUE(firma_id, kod)
);

CREATE TABLE IF NOT EXISTS banka_hareketleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    banka_id INTEGER NOT NULL REFERENCES banka_kartlari(id) ON DELETE CASCADE,
    tarih TEXT NOT NULL,
    dekont_no TEXT DEFAULT '',
    islem_turu TEXT NOT NULL, -- GELEN_HAVALE, GIDEN_HAVALE, YATIRILAN, CEKILEN, POS_TAHSILAT, MASRAF
    cari_id INTEGER DEFAULT NULL,
    satici_kodu TEXT DEFAULT '',
    karsi_muh_kodu TEXT DEFAULT '',
    aciklama TEXT DEFAULT '',
    giris REAL NOT NULL DEFAULT 0.0,
    cikis REAL NOT NULL DEFAULT 0.0,
    kaynak_modul TEXT DEFAULT 'BANKA',
    kaynak_id INTEGER DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS cek_senet_bordrolar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    bordro_no TEXT NOT NULL,
    bordro_turu TEXT NOT NULL DEFAULT 'GIRIS', -- GIRIS (Müşteri Giriş), CIKIS_CARI (Ciro / Satıcıya Çıkış), CIKIS_BANKA_TAHSIL, CIKIS_BANKA_TEMINAT, KENDI_EVRAKIMIZ (Firma Çeki/Borç Senedi)
    tarih TEXT NOT NULL,
    cari_id INTEGER DEFAULT NULL REFERENCES cari_kartlar(id) ON DELETE SET NULL,
    banka_id INTEGER DEFAULT NULL REFERENCES banka_kartlari(id) ON DELETE SET NULL,
    satici_kodu TEXT DEFAULT '',
    aciklama TEXT DEFAULT '',
    toplam_tutar REAL NOT NULL DEFAULT 0.0,
    belge_adedi INTEGER NOT NULL DEFAULT 0,
    cek_adedi INTEGER NOT NULL DEFAULT 0,
    cek_toplam REAL NOT NULL DEFAULT 0.0,
    senet_adedi INTEGER NOT NULL DEFAULT 0,
    senet_toplam REAL NOT NULL DEFAULT 0.0,
    ortalama_vade_gun INTEGER NOT NULL DEFAULT 0,
    ortalama_vade_tarih TEXT DEFAULT '',
    entegre_edildi INTEGER NOT NULL DEFAULT 0,
    UNIQUE(firma_id, bordro_no)
);

CREATE TABLE IF NOT EXISTS cek_senetler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    bordro_id INTEGER DEFAULT NULL REFERENCES cek_senet_bordrolar(id) ON DELETE CASCADE,
    portfoy_no TEXT NOT NULL,
    evrak_tipi TEXT NOT NULL, -- MUSTERI_CEKI, MUSTERI_SENEDI, FIRMA_CEKI, BORC_SENEDI
    durum TEXT NOT NULL DEFAULT 'PORTFOYDE', -- PORTFOYDE, CIROLU, TAHSILDE, TAHSIL_EDILDI, ODENDI, PROTESTOLU, IADE_EDILDI
    kayit_tarihi TEXT NOT NULL,
    vade_tarihi TEXT NOT NULL,
    evrak_no TEXT DEFAULT '',
    banka_adi TEXT DEFAULT '',
    sube_adi TEXT DEFAULT '',
    hesap_no TEXT DEFAULT '',
    kesideci TEXT DEFAULT '',
    cari_id INTEGER DEFAULT NULL REFERENCES cari_kartlar(id) ON DELETE SET NULL,
    ciro_cari_id INTEGER DEFAULT NULL REFERENCES cari_kartlar(id) ON DELETE SET NULL,
    banka_id INTEGER DEFAULT NULL REFERENCES banka_kartlari(id) ON DELETE SET NULL,
    tutar REAL NOT NULL DEFAULT 0.0,
    aciklama TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS gelir_gider_hareketleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    tarih TEXT NOT NULL,
    belge_no TEXT DEFAULT '',
    tur TEXT NOT NULL, -- GELIR, GIDER
    kategori TEXT NOT NULL,
    aciklama TEXT DEFAULT '',
    odeme_yeri TEXT NOT NULL DEFAULT 'KASA', -- KASA, BANKA
    kasa_id INTEGER DEFAULT NULL,
    banka_id INTEGER DEFAULT NULL,
    muhasebe_kodu TEXT DEFAULT '770.20',
    kdv_orani REAL NOT NULL DEFAULT 20.0,
    matrah REAL NOT NULL DEFAULT 0.0,
    kdv_tutari REAL NOT NULL DEFAULT 0.0,
    toplam_tutar REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS personeller (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    sicil_no TEXT NOT NULL,
    tc_no TEXT NOT NULL,
    ad_soyad TEXT NOT NULL,
    gorevi TEXT DEFAULT 'Muhasebe Elemanı',
    departman TEXT DEFAULT 'Genel Yönetim',
    sgk_statu TEXT DEFAULT 'NORMAL', -- NORMAL (4/a), EMEKLI (SGDP), CIRAK
    tesvik_5510 INTEGER NOT NULL DEFAULT 1, -- 1: 5510 %5 İşveren Hazine Teşviki Var
    engellilik_derecesi INTEGER NOT NULL DEFAULT 0, -- 0: Yok, 1, 2, 3
    ise_giris_tarihi TEXT NOT NULL,
    isten_cikis_tarihi TEXT DEFAULT '',
    cikis_kodu TEXT DEFAULT '',
    ucret_tipi TEXT NOT NULL DEFAULT 'AYLIK', -- AYLIK, GUNLUK, SAATLIK
    brut_ucret REAL NOT NULL DEFAULT 26005.50,
    asgari_ucretli INTEGER NOT NULL DEFAULT 0,
    medeni_durum TEXT DEFAULT 'BEKAR',
    cocuk_sayisi INTEGER DEFAULT 0,
    banka_adi TEXT DEFAULT 'İŞ BANKASI',
    iban TEXT DEFAULT '',
    telefon TEXT DEFAULT '',
    email TEXT DEFAULT '',
    adres TEXT DEFAULT '',
    gider_hesap_kodu TEXT DEFAULT '770.01',
    kanun_no TEXT DEFAULT '05510', -- 05510, 05746 (Ar-Ge Kanunu), 04691 (Teknoloji Geliştirme Bölgesi), 00000 (Kanunsuz)
    arge_gv_kodu TEXT DEFAULT 'H', -- T (Teknokent), E (Doktoralı), L (Yüksek Lisans), H (Normal/Diğer), D (Teknokent Destek Personeli)
    sube_kodu TEXT DEFAULT '01',
    sube_adi TEXT DEFAULT 'Merkez Şube',
    tahakkuk_sekli TEXT DEFAULT 'BRUT', -- BRUT, NET
    personel_grubu TEXT DEFAULT 'NORMAL', -- NORMAL, STAJYER, CIRAK, YONETICI, EMEKLI, ARGE
    otomatik_bes TEXT DEFAULT 'E', -- E (Evet), H (Hayır)
    aktif INTEGER NOT NULL DEFAULT 1,
    UNIQUE(firma_id, sicil_no)
);

CREATE TABLE IF NOT EXISTS bordrolar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    donem_ay INTEGER NOT NULL, -- 1..12
    donem_yil INTEGER NOT NULL,
    prim_gun INTEGER NOT NULL DEFAULT 30,
    normal_gun INTEGER NOT NULL DEFAULT 30,
    hafta_tatili_gun INTEGER NOT NULL DEFAULT 0,
    resmi_tatil_gun INTEGER NOT NULL DEFAULT 0,
    izin_gun INTEGER NOT NULL DEFAULT 0,
    rapor_gun INTEGER NOT NULL DEFAULT 0,
    eksik_gun INTEGER NOT NULL DEFAULT 0,
    eksik_gun_nedeni TEXT DEFAULT '',
    mesai_saat REAL NOT NULL DEFAULT 0.0,
    mesai_ucreti REAL NOT NULL DEFAULT 0.0,
    ek_kazanc REAL NOT NULL DEFAULT 0.0,
    brut_kazanc REAL NOT NULL DEFAULT 0.0,
    sgk_isci_payi REAL NOT NULL DEFAULT 0.0,
    issizlik_isci_payi REAL NOT NULL DEFAULT 0.0,
    gelir_vergisi_matrahi REAL NOT NULL DEFAULT 0.0,
    kumulatif_gv_matrahi REAL NOT NULL DEFAULT 0.0,
    hesaplanan_gv REAL NOT NULL DEFAULT 0.0,
    istisna_gv REAL NOT NULL DEFAULT 0.0,
    odenecek_gv REAL NOT NULL DEFAULT 0.0,
    hesaplanan_dv REAL NOT NULL DEFAULT 0.0,
    istisna_dv REAL NOT NULL DEFAULT 0.0,
    odenecek_dv REAL NOT NULL DEFAULT 0.0,
    kesinti_avans REAL NOT NULL DEFAULT 0.0,
    kesinti_bes REAL NOT NULL DEFAULT 0.0,
    kesinti_icra REAL NOT NULL DEFAULT 0.0,
    kesintiler_toplami REAL NOT NULL DEFAULT 0.0,
    net_odenen REAL NOT NULL DEFAULT 0.0,
    sgk_isveren_payi REAL NOT NULL DEFAULT 0.0,
    issizlik_isveren_payi REAL NOT NULL DEFAULT 0.0,
    toplam_isveren_maliyeti REAL NOT NULL DEFAULT 0.0,
    kanun_no TEXT DEFAULT '05510',
    arge_bolge_ici_gun INTEGER NOT NULL DEFAULT 0,
    arge_bolge_disi_gun INTEGER NOT NULL DEFAULT 0,
    arge_sgk_isveren_destegi REAL NOT NULL DEFAULT 0.0,
    arge_gv_terkin_tutari REAL NOT NULL DEFAULT 0.0,
    arge_dv_istisna_tutari REAL NOT NULL DEFAULT 0.0,
    entegre_edildi INTEGER NOT NULL DEFAULT 0,
    UNIQUE(firma_id, personel_id, donem_ay, donem_yil)
);

-- 5746 Sayılı Kanun Ar-Ge ve 4691 Sayılı Teknoloji Geliştirme Bölgesi Projeleri
CREATE TABLE IF NOT EXISTS arge_projeleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    teknopark_bolge_adi TEXT DEFAULT '',
    proje_kodu TEXT NOT NULL,
    proje_adi TEXT DEFAULT '',
    baslangic_tarihi TEXT NOT NULL,
    bitis_tarihi TEXT NOT NULL,
    teknoloji_bolgesi_mi TEXT DEFAULT 'H', -- 'E' (Evet - 4691), 'H' (Hayır - 5746 Ar-Ge Merkezi)
    aciklama TEXT DEFAULT '',
    UNIQUE(firma_id, proje_kodu)
);

-- 5746 Proje Personel Eşleştirme ve Toplam Çalışma Süresi
CREATE TABLE IF NOT EXISTS arge_proje_personelleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    proje_id INTEGER NOT NULL REFERENCES arge_projeleri(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    proje_kodu TEXT NOT NULL,
    ad_soyad TEXT NOT NULL,
    tc_no TEXT NOT NULL,
    toplam_calisma_suresi_saat REAL NOT NULL DEFAULT 0.0,
    gorev_tanimi TEXT DEFAULT 'Ar-Ge Personeli',
    UNIQUE(firma_id, proje_id, personel_id)
);

-- 5746 Aylık Takip ve Bölge İçi / Dışı Gün Sayıları (Bordro Öncesi Doldurulan Tablo)
CREATE TABLE IF NOT EXISTS arge_aylik_takip (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    donem_ay INTEGER NOT NULL, -- 1..12
    donem_yil INTEGER NOT NULL,
    bolge_ici_gun INTEGER NOT NULL DEFAULT 0,
    bolge_disi_gun INTEGER NOT NULL DEFAULT 0,
    bolge_disi_personel_turu TEXT DEFAULT '', -- 'AR-GE PERSONELİ', 'DESTEK PERSONELİ', 'YÖNETİCİ'
    gv_istisnasi_ucrete_ilave TEXT DEFAULT 'E', -- 'E' (Evet), 'H' (Hayır)
    dv_istisnasi_ucrete_ilave TEXT DEFAULT 'E', -- 'E' (Evet), 'H' (Hayır)
    proje_kodu TEXT DEFAULT '',
    UNIQUE(firma_id, personel_id, donem_ay, donem_yil)
);

-- Zirve Masaüstü Kıdem ve İhbar Tazminatı Bordroları
CREATE TABLE IF NOT EXISTS kidem_ihbar_kayitlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    bordro_turu TEXT NOT NULL DEFAULT 'KIDEM', -- 'KIDEM', 'IHBAR', 'KIDEM_IHBAR'
    hesaplama_sekli TEXT NOT NULL DEFAULT 'GUNLUK', -- 'GUNLUK', 'AYLIK'
    islem_tarihi TEXT NOT NULL,
    ise_giris_tarihi TEXT NOT NULL,
    isten_cikis_tarihi TEXT NOT NULL,
    fesih_nedeni TEXT NOT NULL DEFAULT 'ISVEREN_FESHI',
    toplam_gun INTEGER NOT NULL DEFAULT 0,
    hizmet_yil INTEGER NOT NULL DEFAULT 0,
    hizmet_ay INTEGER NOT NULL DEFAULT 0,
    hizmet_gun INTEGER NOT NULL DEFAULT 0,
    ucretsiz_izin_gun INTEGER NOT NULL DEFAULT 0,
    son_aylik_ucret REAL NOT NULL DEFAULT 0.0,
    ek_odeme_ikramiye REAL NOT NULL DEFAULT 0.0,
    ek_odeme_yol REAL NOT NULL DEFAULT 0.0,
    ek_odeme_yemek REAL NOT NULL DEFAULT 0.0,
    ek_odeme_cocuk REAL NOT NULL DEFAULT 0.0,
    ek_odeme_yakacak REAL NOT NULL DEFAULT 0.0,
    ek_odeme_giysi REAL NOT NULL DEFAULT 0.0,
    ek_odeme_diger REAL NOT NULL DEFAULT 0.0,
    kidem_tavani REAL NOT NULL DEFAULT 0.0,
    kideme_esas_ucret REAL NOT NULL DEFAULT 0.0,
    brut_kidem REAL NOT NULL DEFAULT 0.0,
    kidem_dv REAL NOT NULL DEFAULT 0.0,
    net_kidem REAL NOT NULL DEFAULT 0.0,
    ihbar_esas_hafta INTEGER NOT NULL DEFAULT 0,
    ihbar_esas_gun INTEGER NOT NULL DEFAULT 0,
    ihbar_gunluk_ucret REAL NOT NULL DEFAULT 0.0,
    brut_ihbar REAL NOT NULL DEFAULT 0.0,
    ihbar_gv REAL NOT NULL DEFAULT 0.0,
    ihbar_dv REAL NOT NULL DEFAULT 0.0,
    net_ihbar REAL NOT NULL DEFAULT 0.0,
    toplam_odenecek_net REAL NOT NULL DEFAULT 0.0,
    odeme_sekli TEXT NOT NULL DEFAULT 'BANKA', -- 'BANKA', 'NAKIT'
    kayit_zamani TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS demirbaslar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kod TEXT NOT NULL,
    ad TEXT NOT NULL,
    alis_tarihi TEXT NOT NULL,
    fatura_no TEXT DEFAULT '',
    alis_bedeli REAL NOT NULL DEFAULT 0.0,
    kdv_orani REAL NOT NULL DEFAULT 20.0,
    faydali_omur_yil INTEGER NOT NULL DEFAULT 5,
    amortisman_yontemi TEXT NOT NULL DEFAULT 'NORMAL', -- NORMAL, AZALAN
    aktif_hesap_kodu TEXT NOT NULL DEFAULT '255.01',
    birikmis_amort_kodu TEXT NOT NULL DEFAULT '257.01',
    gider_hesap_kodu TEXT NOT NULL DEFAULT '770.50',
    -- Zirve Masaüstü Resmi Demirbaş Özellikleri:
    sabit_kiymet_kodu TEXT DEFAULT '',
    alinan_cari_unvan TEXT DEFAULT '',
    alinan_vkn_tckn TEXT DEFAULT '',
    alinan_cari_kod TEXT DEFAULT '320.01',
    alis_kdv_hesap_kodu TEXT DEFAULT '191.20',
    onceki_birikmis_amortisman REAL NOT NULL DEFAULT 0.0,
    onceki_amortisman_yili INTEGER NOT NULL DEFAULT 0,
    -- Satış Bilgileri
    satildi INTEGER NOT NULL DEFAULT 0,
    satis_tarihi TEXT DEFAULT '',
    satis_fatura_no TEXT DEFAULT '',
    satis_bedeli REAL NOT NULL DEFAULT 0.0,
    satilan_cari_kod TEXT DEFAULT '120.01',
    satis_kdv_hesap_kodu TEXT DEFAULT '391.20',
    satis_kar_hesap_kodu TEXT DEFAULT '679.01',
    satis_zarar_hesap_kodu TEXT DEFAULT '689.01',
    -- Binek Araç ve Kıst Amortisman
    binek_oto_mu INTEGER NOT NULL DEFAULT 0,
    kist_amortisman INTEGER NOT NULL DEFAULT 0,
    otv_tutari REAL NOT NULL DEFAULT 0.0,
    kdv_otv_maliyete_eklensin INTEGER NOT NULL DEFAULT 1,
    amortismana_kkeg_eklensin INTEGER NOT NULL DEFAULT 0,
    kkeg_hesap_kodu TEXT DEFAULT '689.99',
    kdv_otv_gider_kodu TEXT DEFAULT '770.90',
    kdv_otv_kkeg_kodu TEXT DEFAULT '689.98',
    -- 7338 ve 7326 Yeniden Değerleme & Enflasyon Düzeltmesi
    yeniden_degerleme_orani REAL NOT NULL DEFAULT 0.0,
    deger_artisi REAL NOT NULL DEFAULT 0.0,
    amortisman_deger_artisi REAL NOT NULL DEFAULT 0.0,
    net_deger_artisi REAL NOT NULL DEFAULT 0.0,
    deger_artis_fonu_kodu TEXT DEFAULT '522.01',
    degerleme_vergisi_tutari REAL NOT NULL DEFAULT 0.0,
    iktisadi_kiymet_niteligi TEXT DEFAULT 'AMORTİSMANA TABİ DİĞER İKTİSADİ KIYMETLER',
    UNIQUE(firma_id, kod)
);

CREATE TABLE IF NOT EXISTS saticilar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kod TEXT NOT NULL,
    ad_soyad TEXT NOT NULL,
    telefon TEXT DEFAULT '',
    eposta TEXT DEFAULT '',
    komisyon_orani REAL NOT NULL DEFAULT 0.0,
    aktif INTEGER NOT NULL DEFAULT 1,
    UNIQUE(firma_id, kod)
);

CREATE TABLE IF NOT EXISTS depolar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kod TEXT NOT NULL,
    ad TEXT NOT NULL,
    yetkili TEXT DEFAULT '',
    telefon TEXT DEFAULT '',
    adres TEXT DEFAULT '',
    aciklama TEXT DEFAULT '',
    aktif INTEGER NOT NULL DEFAULT 1,
    UNIQUE(firma_id, kod)
);

CREATE TABLE IF NOT EXISTS stok_sayim_fisleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    sayim_no TEXT NOT NULL,
    tarih TEXT NOT NULL,
    depo_kodu TEXT NOT NULL DEFAULT 'MERKEZ',
    stok_id INTEGER NOT NULL REFERENCES stok_kartlari(id) ON DELETE CASCADE,
    stok_kodu TEXT NOT NULL,
    stok_adi TEXT NOT NULL,
    kayitli_miktar REAL NOT NULL DEFAULT 0.0,
    sayim_miktari REAL NOT NULL DEFAULT 0.0,
    fark_miktari REAL NOT NULL DEFAULT 0.0, -- sayim_miktari - kayitli_miktar
    islem_durumu TEXT NOT NULL DEFAULT 'ISLENDI', -- ISLENDI, TASLAK
    bagli_hareket_id INTEGER DEFAULT NULL,
    aciklama TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS stok_seri_nolar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    stok_id INTEGER NOT NULL REFERENCES stok_kartlari(id) ON DELETE CASCADE,
    seri_no TEXT NOT NULL,
    depo_kodu TEXT NOT NULL DEFAULT 'MERKEZ',
    durum TEXT NOT NULL DEFAULT 'STOKTA', -- STOKTA, SATILDI, ARIZA, SERVIS, ONARILDI, MUSTERIYE_TESLIM, DEFOLU
    giris_tarihi TEXT NOT NULL,
    giris_belge_turu TEXT DEFAULT 'FATURA_ALIS', -- FATURA_ALIS, IRSALIYE_ACILIS, DEVIR, SAYIM
    giris_evrak_no TEXT DEFAULT '',
    cikis_tarihi TEXT DEFAULT '',
    cikis_belge_turu TEXT DEFAULT '', -- FATURA_SATIS, IRSALIYE_SEVK
    cikis_evrak_no TEXT DEFAULT '',
    cari_unvan TEXT DEFAULT '',
    son_islem_tarihi TEXT DEFAULT '',
    servis_notu TEXT DEFAULT '',
    UNIQUE(firma_id, stok_id, seri_no)
);

CREATE TABLE IF NOT EXISTS stok_seri_no_hareketleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    seri_no_id INTEGER NOT NULL REFERENCES stok_seri_nolar(id) ON DELETE CASCADE,
    tarih TEXT NOT NULL,
    islem_turu TEXT NOT NULL, -- GIRIS, CIKIS, DURUM_DEGISIKLIGI
    eski_durum TEXT DEFAULT '',
    yeni_durum TEXT NOT NULL,
    belge_turu TEXT DEFAULT '',
    evrak_no TEXT DEFAULT '',
    aciklama TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS gayrimenkuller (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    kod TEXT NOT NULL,
    aciklama TEXT NOT NULL DEFAULT 'Merkez',
    kira_baslangic TEXT NOT NULL, -- YYYY-MM-DD
    kira_bitis TEXT NOT NULL,     -- YYYY-MM-DD
    kira_ucreti REAL NOT NULL DEFAULT 0.0,
    kira_suresi TEXT NOT NULL DEFAULT 'AYLIK', -- AYLIK, YILLIK
    ucret_turu TEXT NOT NULL DEFAULT 'NET',    -- NET, BRUT
    stopaj_orani REAL NOT NULL DEFAULT 20.0,
    brut_ucret REAL NOT NULL DEFAULT 0.0,
    net_ucret REAL NOT NULL DEFAULT 0.0,
    stopaj_tutari REAL NOT NULL DEFAULT 0.0,
    adres TEXT DEFAULT '',
    isyeri_adres_no TEXT DEFAULT '',
    masraf_merkezi TEXT DEFAULT '',
    muhasebe_fisi_kesilsin INTEGER NOT NULL DEFAULT 1,
    brut_hesap_kodu TEXT NOT NULL DEFAULT '770.03',
    stopaj_hesap_kodu TEXT NOT NULL DEFAULT '360.01',
    net_hesap_kodu TEXT NOT NULL DEFAULT '100.01', -- 100.01, 102.01, 329.01 vb.
    mal_sahibi_ad_soyad TEXT DEFAULT '',
    mal_sahibi_vkn_tckn TEXT DEFAULT '',
    mal_sahibi_iban TEXT DEFAULT '',
    mal_sahibi_telefon TEXT DEFAULT '',
    odeme_notlari TEXT DEFAULT '',
    aktif INTEGER NOT NULL DEFAULT 1,
    UNIQUE(firma_id, kod)
);

CREATE TABLE IF NOT EXISTS kira_tahakkuklari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    gayrimenkul_id INTEGER NOT NULL REFERENCES gayrimenkuller(id) ON DELETE CASCADE,
    yil INTEGER NOT NULL,
    ay INTEGER NOT NULL,
    tahakkuk_tarihi TEXT NOT NULL, -- YYYY-MM-DD
    brut_tutar REAL NOT NULL DEFAULT 0.0,
    stopaj_orani REAL NOT NULL DEFAULT 20.0,
    stopaj_tutari REAL NOT NULL DEFAULT 0.0,
    net_tutar REAL NOT NULL DEFAULT 0.0,
    muhasebelesti INTEGER NOT NULL DEFAULT 0,
    fis_id INTEGER DEFAULT NULL REFERENCES muhasebe_fisleri(id) ON DELETE SET NULL,
    isletme_kayit_id INTEGER DEFAULT NULL REFERENCES isletme_kayitlari(id) ON DELETE SET NULL,
    aciklama TEXT DEFAULT '',
    UNIQUE(firma_id, gayrimenkul_id, yil, ay)
);

CREATE TABLE IF NOT EXISTS gib_ebelgeler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    belge_no TEXT NOT NULL,
    ettn TEXT DEFAULT '',
    belge_turu TEXT NOT NULL DEFAULT 'EARSIV', -- EARSIV, EFATURA, EARSIV_5000_30000
    yon TEXT NOT NULL DEFAULT 'GELEN', -- GELEN (Alış), GIDEN (Satış)
    tarih TEXT NOT NULL,
    vkn_tckn TEXT NOT NULL,
    unvan TEXT NOT NULL,
    vergi_dairesi TEXT DEFAULT '',
    para_birimi TEXT DEFAULT 'TRY',
    matrah REAL NOT NULL DEFAULT 0.0,
    kdv_orani REAL NOT NULL DEFAULT 20.0,
    kdv_tutari REAL NOT NULL DEFAULT 0.0,
    toplam_tutar REAL NOT NULL DEFAULT 0.0,
    odenecek_tutar REAL NOT NULL DEFAULT 0.0,
    aciklama TEXT DEFAULT '',
    durum TEXT NOT NULL DEFAULT 'KAYDEDILDI', -- KAYDEDILDI, MUHASEBELESTI, HATA
    hata_mesaji TEXT DEFAULT '',
    entegrator_kodu TEXT DEFAULT 'GIB_PORTAL',
    muhasebe_fis_id INTEGER DEFAULT NULL REFERENCES muhasebe_fisleri(id) ON DELETE SET NULL,
    isletme_kayit_id INTEGER DEFAULT NULL REFERENCES isletme_kayitlari(id) ON DELETE SET NULL,
    stok_kodu TEXT DEFAULT '',
    UNIQUE(firma_id, belge_no)
);

CREATE TABLE IF NOT EXISTS gib_ebelge_raporlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    rapor_tarihi TEXT NOT NULL,
    entegrator_kodu TEXT DEFAULT 'GIB_PORTAL',
    belge_sayisi INTEGER NOT NULL DEFAULT 0,
    hata_sayisi INTEGER NOT NULL DEFAULT 0,
    hata_mesaji TEXT DEFAULT '',
    durum TEXT NOT NULL DEFAULT 'TAMAMLANDI',
    olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS smmm_ayarlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vkn_tckn TEXT NOT NULL DEFAULT '',
    ad_soyad TEXT NOT NULL DEFAULT '',
    unvan TEXT NOT NULL DEFAULT 'SMMM',
    vergi_dairesi TEXT NOT NULL DEFAULT '',
    telefon TEXT NOT NULL DEFAULT '',
    eposta TEXT NOT NULL DEFAULT '',
    oda_sicil_no TEXT NOT NULL DEFAULT '',
    ebeyan_kullanici_kodu TEXT NOT NULL DEFAULT '',
    ebeyan_parola TEXT NOT NULL DEFAULT '',
    ebeyan_sifre TEXT NOT NULL DEFAULT '',
    sozlesme_no TEXT NOT NULL DEFAULT '',
    sozlesme_tarihi TEXT NOT NULL DEFAULT ''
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

CREATE TABLE IF NOT EXISTS icra_dosyalari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    icra_dairesi TEXT NOT NULL,
    dosya_no TEXT NOT NULL,
    alacakli_adi TEXT NOT NULL,
    toplam_borc REAL NOT NULL DEFAULT 0.0,
    kalan_borc REAL NOT NULL DEFAULT 0.0,
    kesinti_turu TEXT NOT NULL DEFAULT 'ORAN_1_4', -- ORAN_1_4 (%25 net maas), SABIT_TUTAR
    kesinti_orani REAL NOT NULL DEFAULT 25.0,
    sabit_kesinti_tutari REAL NOT NULL DEFAULT 0.0,
    baslangic_yil INTEGER NOT NULL DEFAULT 2026,
    baslangic_ay INTEGER NOT NULL DEFAULT 1,
    oncelik_sirasi INTEGER NOT NULL DEFAULT 1,
    durum TEXT NOT NULL DEFAULT 'AKTIF', -- AKTIF, TAMAMLANDI, DURDURULDU
    banka_adi TEXT DEFAULT '',
    iban TEXT DEFAULT '',
    aciklama TEXT DEFAULT '',
    kayit_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS nafaka_dosyalari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    mahkeme_veya_daire TEXT NOT NULL,
    dosya_no TEXT NOT NULL,
    alacakli_adi TEXT NOT NULL,
    aylik_nafaka_tutari REAL NOT NULL DEFAULT 0.0,
    baslangic_yil INTEGER NOT NULL DEFAULT 2026,
    baslangic_ay INTEGER NOT NULL DEFAULT 1,
    durum TEXT NOT NULL DEFAULT 'AKTIF', -- AKTIF, TAMAMLANDI
    banka_adi TEXT DEFAULT '',
    iban TEXT DEFAULT '',
    aciklama TEXT DEFAULT '',
    kayit_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS bes_kayitlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    bes_sirketi TEXT NOT NULL DEFAULT 'ANADOLU_HAYAT', -- ANADOLU_HAYAT, ALLIANZ, AVIVASA, GARANTI_EMEKLILIK, DIGER
    kesinti_orani REAL NOT NULL DEFAULT 3.0, -- Yasal zorunlu BES oranı %3
    sabit_kesinti_tutari REAL NOT NULL DEFAULT 0.0,
    baslangic_tarihi TEXT NOT NULL DEFAULT '',
    durum TEXT NOT NULL DEFAULT 'AKTIF', -- AKTIF, AYRILDI, CAYMA
    sozlesme_no TEXT DEFAULT '',
    kayit_tarihi TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(firma_id, personel_id)
);

-- Zirve Masaüstü Bordro/Personel Fazla Mesai Kayıtları
-- 1: Hafta İçi (%50 zamlı / 1.5x)
-- 2: Resmi / Dini Bayram Tatili (1.5x veya 2.0x)
-- 3: Hafta Sonu Tatili (%100 zamlı / 2.0x)
CREATE TABLE IF NOT EXISTS personel_mesai_kayitlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    mesai_tarihi TEXT NOT NULL, -- YYYY-MM-DD
    mesai_tipi INTEGER NOT NULL DEFAULT 1, -- 1: Hafta İçi, 2: Resmi Bayram, 3: Hafta Sonu
    saat REAL NOT NULL DEFAULT 0.0,
    carpan REAL NOT NULL DEFAULT 1.5, -- 1.5, 2.0 vs.
    saat_ucreti REAL NOT NULL DEFAULT 0.0,
    tutar REAL NOT NULL DEFAULT 0.0,
    aciklama TEXT DEFAULT '',
    kayit_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Zirve Masaüstü Personel Ek Ödeme Cetveli (Prim, Yol, Yemek, İkramiye, vb.)
CREATE TABLE IF NOT EXISTS personel_ek_odemeler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    donem_yil INTEGER NOT NULL,
    donem_ay INTEGER NOT NULL,
    odeme_adi TEXT NOT NULL, -- Prim, Yol, Yemek, İkramiye, vb.
    hesaplama_turu TEXT NOT NULL DEFAULT 'SABIT_TUTAR', -- SABIT_TUTAR, CARPAN_CG (Çalışma Günü)
    deger REAL NOT NULL DEFAULT 0.0, -- Günlük birim tutar veya sabit tutar
    carpan_tipi TEXT DEFAULT 'CG', -- CG (Çalışma Günü) veya SABIT
    tutar REAL NOT NULL DEFAULT 0.0, -- Nihai hesaplanan tutar
    net_mi INTEGER NOT NULL DEFAULT 0, -- 1: Net, 0: Brüt
    sgk_matrah INTEGER NOT NULL DEFAULT 1, -- Sigorta matrahına dahil mi (1: E, 0: H)
    gv_matrah INTEGER NOT NULL DEFAULT 1,  -- Gelir vergisi matrahına dahil mi (1: E, 0: H)
    dv_matrah INTEGER NOT NULL DEFAULT 1,  -- Damga vergisi matrahına dahil mi (1: E, 0: H)
    kayit_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Zirve Masaüstü Personel Ek Kesinti Cetveli (Kasa Tazminatı, Özel Sigorta, vb.)
CREATE TABLE IF NOT EXISTS personel_ek_kesintiler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    donem_yil INTEGER NOT NULL,
    donem_ay INTEGER NOT NULL,
    kesinti_adi TEXT NOT NULL, -- Kasa Tazminatı, Özel Sigorta, vb.
    tutar REAL NOT NULL DEFAULT 0.0,
    sgk_matrah INTEGER NOT NULL DEFAULT 0, -- Sigorta matrahından düşülsün mü (1: E, 0: H)
    gv_matrah INTEGER NOT NULL DEFAULT 0,  -- Gelir vergisi matrahından düşülsün mü (1: E, 0: H)
    dv_matrah INTEGER NOT NULL DEFAULT 0,  -- Damga vergisi matrahından düşülsün mü (1: E, 0: H)
    kayit_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Zirve Masaüstü Personel Avans Cetveli (Bordroda kesinti_avans olarak net ücretten kesilir)
CREATE TABLE IF NOT EXISTS personel_avanslar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    donem_yil INTEGER NOT NULL,
    donem_ay INTEGER NOT NULL,
    avans_tarihi TEXT NOT NULL, -- YYYY-MM-DD
    avans_tutari REAL NOT NULL DEFAULT 0.0,
    odeme_sekli TEXT DEFAULT 'BANKA', -- BANKA, KASA
    aciklama TEXT DEFAULT '',
    durum TEXT NOT NULL DEFAULT 'AKTIF', -- AKTIF, KESILDI, IPTAL
    kayit_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Zirve Masaüstü Personel İzin Cetveli (Yıllık İzin, Ücretsiz İzin, Rapor, Mazeret vb.)
CREATE TABLE IF NOT EXISTS personel_izinler (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    izin_tipi TEXT NOT NULL DEFAULT 'YILLIK_IZIN', -- YILLIK_IZIN, UCRETSIZ_IZIN, RAPOR, MAZERET, EVLILIK, DOGUM
    baslangic_tarihi TEXT NOT NULL, -- YYYY-MM-DD
    bitis_tarihi TEXT NOT NULL,     -- YYYY-MM-DD
    gun_sayisi INTEGER NOT NULL DEFAULT 1,
    ucretli_mi INTEGER NOT NULL DEFAULT 1, -- 1: Ücretli, 0: Ücretsiz
    aciklama TEXT DEFAULT '',
    kayit_tarihi TEXT DEFAULT CURRENT_TIMESTAMP
);

-- Zirve Masaüstü Aylık Günlük Puantaj Cetveli (31 Günlük N/H/T/Y/R/Ü/M/D/K Kodları)
CREATE TABLE IF NOT EXISTS personel_puantaj_gunluk (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    personel_id INTEGER NOT NULL REFERENCES personeller(id) ON DELETE CASCADE,
    yil INTEGER NOT NULL,
    ay INTEGER NOT NULL,
    gun_json TEXT NOT NULL DEFAULT '{}',
    eksik_gun_nedeni TEXT DEFAULT '',
    fazla_mesai_saat REAL NOT NULL DEFAULT 0.0,
    aciklama TEXT DEFAULT '',
    guncelleme_tarihi TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(firma_id, personel_id, yil, ay)
);

-- Zirve Masaüstü Bordro/Personel Ayarlar [F7] ve Yasal Parametreler
CREATE TABLE IF NOT EXISTS bordro_parametreleri (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    yil INTEGER NOT NULL DEFAULT 2026,
    taban_ucret REAL NOT NULL DEFAULT 26005.50, -- SGK Tabanı (Brüt Asgari Ücret)
    tavan_ucret REAL NOT NULL DEFAULT 195041.25, -- SGK Tavanı (7.5 Katı)
    asgari_ucret_net REAL NOT NULL DEFAULT 22104.68,
    sgk_isci_orani REAL NOT NULL DEFAULT 14.0,
    issizlik_isci_orani REAL NOT NULL DEFAULT 1.0,
    sgk_isveren_orani REAL NOT NULL DEFAULT 20.5,
    sgk_5510_indirim_orani REAL NOT NULL DEFAULT 5.0,
    issizlik_isveren_orani REAL NOT NULL DEFAULT 2.0,
    sgdp_isci_orani REAL NOT NULL DEFAULT 7.5,
    sgdp_isveren_orani REAL NOT NULL DEFAULT 24.5,
    damga_vergisi_orani REAL NOT NULL DEFAULT 0.00759,
    engelli_1_muafiyet REAL NOT NULL DEFAULT 6900.0,
    engelli_2_muafiyet REAL NOT NULL DEFAULT 4000.0,
    engelli_3_muafiyet REAL NOT NULL DEFAULT 1700.0,
    yemek_istisnasi_gunluk REAL NOT NULL DEFAULT 170.0,
    yol_istisnasi_gunluk REAL NOT NULL DEFAULT 88.0,
    mesai_1_hafta_ici_orani REAL NOT NULL DEFAULT 1.5,
    mesai_2_bayram_orani REAL NOT NULL DEFAULT 1.5,
    mesai_3_hafta_sonu_orani REAL NOT NULL DEFAULT 2.0,
    otomatik_bes_orani REAL NOT NULL DEFAULT 3.0,
    varsayilan_kanun_no TEXT DEFAULT '05510',
    guncelleme_tarihi TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(firma_id, yil)
);

-- ==============================================================================
-- ZİRVE MASAÜSTÜ: YENİLENEN SERBEST MESLEK MAKBUZU (SMM / e-SMM) MODÜLÜ TABLOLARI
-- ==============================================================================
CREATE TABLE IF NOT EXISTS serbest_meslek_tanimlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    aktif_mi INTEGER NOT NULL DEFAULT 1,
    ucret_turu TEXT NOT NULL DEFAULT 'BRUT', -- BRUT, NET
    ucret REAL NOT NULL DEFAULT 0.0,
    kdv_orani REAL NOT NULL DEFAULT 20.0,
    stopaj_orani REAL NOT NULL DEFAULT 20.0,
    kdv_tevkifat_kodu TEXT DEFAULT 'YOK', -- YOK, 2/10, 5/10, 7/10, 9/10, 10/10
    kdv_tevkifat_pay INTEGER NOT NULL DEFAULT 0,
    kdv_tevkifat_payda INTEGER NOT NULL DEFAULT 10,
    urun_hizmet_aciklama TEXT DEFAULT 'Mali Müşavirlik ve Muhasebe Hizmet Bedeli',
    istigal_konusu TEXT DEFAULT '',
    sozlesme_baslangic TEXT DEFAULT '',
    sozlesme_bitis TEXT DEFAULT '',
    aracilik_sozlesme_no TEXT DEFAULT '',
    masraf_merkezi TEXT DEFAULT '',
    sozlesme_seri_no TEXT DEFAULT 'SMM',
    sozlesme_sira_no TEXT DEFAULT '1',
    duzenleme_tarihi TEXT DEFAULT '',
    sozlesme_ucreti REAL NOT NULL DEFAULT 0.0,
    defter_turu TEXT NOT NULL DEFAULT 'BILANCO', -- BILANCO, ISLETME, SERBEST
    muhasebe_fisi_kesilsin INTEGER NOT NULL DEFAULT 1,
    brut_ucret_hesap_kodu TEXT DEFAULT '770.02',
    kdv_hesap_kodu TEXT DEFAULT '191.20',
    net_ucret_hesap_kodu TEXT DEFAULT '320.01',
    stopaj_hesap_kodu TEXT DEFAULT '360.01',
    kdv_tevkifat_hesap_kodu TEXT DEFAULT '360.02',
    musavir_gelir_hesap_kodu TEXT DEFAULT '600.01',
    musavir_kdv_hesap_kodu TEXT DEFAULT '391.20',
    musavir_stopaj_hesap_kodu TEXT DEFAULT '193.01',
    guncelleme_tarihi TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(firma_id)
);

CREATE TABLE IF NOT EXISTS serbest_meslek_makbuzlari (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    makbuz_no TEXT NOT NULL,
    ettn TEXT DEFAULT '',
    makbuz_tarihi TEXT NOT NULL, -- YYYY-MM-DD
    aciklama TEXT DEFAULT '',
    ucret_turu TEXT NOT NULL DEFAULT 'BRUT', -- BRUT, NET
    brut_ucret REAL NOT NULL DEFAULT 0.0,
    stopaj_orani REAL NOT NULL DEFAULT 20.0,
    stopaj_tutari REAL NOT NULL DEFAULT 0.0,
    kdv_orani REAL NOT NULL DEFAULT 20.0,
    hesaplanan_kdv REAL NOT NULL DEFAULT 0.0,
    kdv_tevkifat_kodu TEXT DEFAULT 'YOK',
    kdv_tevkifat_tutari REAL NOT NULL DEFAULT 0.0,
    net_kdv REAL NOT NULL DEFAULT 0.0,
    net_alinan REAL NOT NULL DEFAULT 0.0, -- Net Tutar / Tahsil Edilen = Brüt - Stopaj + Net KDV
    toplam_tutar REAL NOT NULL DEFAULT 0.0,
    durum TEXT NOT NULL DEFAULT 'HAZIRLANDI', -- HAZIRLANDI, GONDERILDI, IMZALANDI, IPTAL_EDILDI
    iptal_aciklamasi TEXT DEFAULT '',
    gonderim_tarihi TEXT DEFAULT '',
    entegre_edildi INTEGER NOT NULL DEFAULT 0,
    fis_id INTEGER DEFAULT NULL REFERENCES muhasebe_fisleri(id) ON DELETE SET NULL,
    isletme_kayit_id INTEGER DEFAULT NULL REFERENCES isletme_kayitlari(id) ON DELETE SET NULL,
    olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(firma_id, makbuz_no)
);

CREATE TABLE IF NOT EXISTS ajanda_notlar (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
    baslik TEXT NOT NULL,
    icerik TEXT NOT NULL DEFAULT '',
    oncelik TEXT NOT NULL DEFAULT 'NORMAL', -- DUSUK, NORMAL, YUKSEK, ACIL
    kategori TEXT NOT NULL DEFAULT 'GENEL', -- GENEL, VERGI, SGK, CARI, MUHASEBE
    hatirlatma_tarihi TEXT DEFAULT '',
    tamamlandi INTEGER NOT NULL DEFAULT 0,
    olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
    guncelleme_zamani TEXT DEFAULT CURRENT_TIMESTAMP
);
"""



def init_schema(conn: sqlite3.Connection) -> None:
    """Veritabanı tablolarını ve yabancı anahtar kısıtlarını başlatır."""
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(SCHEMA_SQL)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(isletme_kayitlari)").fetchall()]
    if "vergi_no" not in cols:
        conn.execute("ALTER TABLE isletme_kayitlari ADD COLUMN vergi_no TEXT DEFAULT ''")
    if "hesap_kodu" not in cols:
        conn.execute("ALTER TABLE isletme_kayitlari ADD COLUMN hesap_kodu TEXT DEFAULT ''")
    if "stok_kodu" not in cols:
        conn.execute("ALTER TABLE isletme_kayitlari ADD COLUMN stok_kodu TEXT DEFAULT ''")
    if "miktar" not in cols:
        conn.execute("ALTER TABLE isletme_kayitlari ADD COLUMN miktar REAL NOT NULL DEFAULT 0.0")

    cs_cols = [r[1] for r in conn.execute("PRAGMA table_info(cek_senetler)").fetchall()]
    if "bordro_id" not in cs_cols:
        conn.execute("ALTER TABLE cek_senetler ADD COLUMN bordro_id INTEGER DEFAULT NULL")
    if "sube_adi" not in cs_cols:
        conn.execute("ALTER TABLE cek_senetler ADD COLUMN sube_adi TEXT DEFAULT ''")
    if "hesap_no" not in cs_cols:
        conn.execute("ALTER TABLE cek_senetler ADD COLUMN hesap_no TEXT DEFAULT ''")

    p_cols = [r[1] for r in conn.execute("PRAGMA table_info(personeller)").fetchall()]
    if "departman" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN departman TEXT DEFAULT 'Genel Yönetim'")
    if "sgk_statu" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN sgk_statu TEXT DEFAULT 'NORMAL'")
    if "tesvik_5510" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN tesvik_5510 INTEGER NOT NULL DEFAULT 1")
    if "engellilik_derecesi" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN engellilik_derecesi INTEGER NOT NULL DEFAULT 0")
    if "isten_cikis_tarihi" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN isten_cikis_tarihi TEXT DEFAULT ''")
    if "cikis_kodu" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN cikis_kodu TEXT DEFAULT ''")
    if "ucret_tipi" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN ucret_tipi TEXT NOT NULL DEFAULT 'AYLIK'")
    if "asgari_ucretli" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN asgari_ucretli INTEGER NOT NULL DEFAULT 0")
    if "banka_adi" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN banka_adi TEXT DEFAULT 'İŞ BANKASI'")
    if "iban" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN iban TEXT DEFAULT ''")
    if "telefon" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN telefon TEXT DEFAULT ''")
    if "email" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN email TEXT DEFAULT ''")
    if "adres" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN adres TEXT DEFAULT ''")
    if "gider_hesap_kodu" not in p_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN gider_hesap_kodu TEXT DEFAULT '770.01'")

    b_cols = [r[1] for r in conn.execute("PRAGMA table_info(bordrolar)").fetchall()]
    if "normal_gun" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN normal_gun INTEGER NOT NULL DEFAULT 30")
    if "hafta_tatili_gun" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN hafta_tatili_gun INTEGER NOT NULL DEFAULT 0")
    if "resmi_tatil_gun" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN resmi_tatil_gun INTEGER NOT NULL DEFAULT 0")
    if "izin_gun" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN izin_gun INTEGER NOT NULL DEFAULT 0")
    if "rapor_gun" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN rapor_gun INTEGER NOT NULL DEFAULT 0")
    if "eksik_gun" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN eksik_gun INTEGER NOT NULL DEFAULT 0")
    if "eksik_gun_nedeni" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN eksik_gun_nedeni TEXT DEFAULT ''")
    if "mesai_saat" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN mesai_saat REAL NOT NULL DEFAULT 0.0")
    if "mesai_ucreti" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN mesai_ucreti REAL NOT NULL DEFAULT 0.0")
    if "ek_kazanc" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN ek_kazanc REAL NOT NULL DEFAULT 0.0")
    if "kumulatif_gv_matrahi" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN kumulatif_gv_matrahi REAL NOT NULL DEFAULT 0.0")
    if "hesaplanan_dv" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN hesaplanan_dv REAL NOT NULL DEFAULT 0.0")
    if "istisna_dv" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN istisna_dv REAL NOT NULL DEFAULT 0.0")
    if "kesinti_avans" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN kesinti_avans REAL NOT NULL DEFAULT 0.0")
    if "kesinti_bes" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN kesinti_bes REAL NOT NULL DEFAULT 0.0")
    if "kesinti_icra" not in b_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN kesinti_icra REAL NOT NULL DEFAULT 0.0")

    # Zirve Finansman / Ticari Satıcı (Plasiyer) & Detaylı Cari Kart Kolonları
    c_cols = [r[1] for r in conn.execute("PRAGMA table_info(cari_kartlar)").fetchall()]
    for col_name, col_def in [
        ("satici_kodu", "TEXT DEFAULT ''"),
        ("kisa_ad", "TEXT DEFAULT ''"),
        ("mukellef_turu", "TEXT DEFAULT 'TUZEL'"),
        ("grup_kodu", "TEXT DEFAULT ''"),
        ("ozel_kod", "TEXT DEFAULT ''"),
        ("efatura_senaryo", "TEXT DEFAULT 'EARSIV'"),
        ("efatura_pk", "TEXT DEFAULT ''"),
        ("aktif", "INTEGER NOT NULL DEFAULT 1"),
        ("yetkili", "TEXT DEFAULT ''"),
        ("telefon2", "TEXT DEFAULT ''"),
        ("faks", "TEXT DEFAULT ''"),
        ("web_sitesi", "TEXT DEFAULT ''"),
        ("ilce", "TEXT DEFAULT ''"),
        ("il", "TEXT DEFAULT ''"),
        ("ulke", "TEXT DEFAULT 'TÜRKİYE'"),
        ("posta_kodu", "TEXT DEFAULT ''"),
        ("sevk_adresi", "TEXT DEFAULT ''"),
        ("para_birimi", "TEXT DEFAULT 'TRY'"),
        ("vade_gun", "INTEGER NOT NULL DEFAULT 0"),
        ("iskonto_orani", "REAL NOT NULL DEFAULT 0.0"),
        ("faiz_orani", "REAL NOT NULL DEFAULT 0.0"),
        ("fiyat_grubu", "TEXT DEFAULT '1'"),
        ("odeme_sekli", "TEXT DEFAULT 'ACIK_HESAP'"),
        ("banka_adi", "TEXT DEFAULT ''"),
        ("banka_sube", "TEXT DEFAULT ''"),
        ("iban", "TEXT DEFAULT ''"),
        ("ticaret_sicil_no", "TEXT DEFAULT ''"),
        ("mersis_no", "TEXT DEFAULT ''"),
        ("notlar", "TEXT DEFAULT ''"),
    ]:
        if col_name not in c_cols:
            conn.execute(f"ALTER TABLE cari_kartlar ADD COLUMN {col_name} {col_def}")

    f_cols = [r[1] for r in conn.execute("PRAGMA table_info(faturalar)").fetchall()]
    if "satici_kodu" not in f_cols:
        conn.execute("ALTER TABLE faturalar ADD COLUMN satici_kodu TEXT DEFAULT ''")

    ir_cols = [r[1] for r in conn.execute("PRAGMA table_info(irsaliye_siparis)").fetchall()]
    if "satici_kodu" not in ir_cols:
        conn.execute("ALTER TABLE irsaliye_siparis ADD COLUMN satici_kodu TEXT DEFAULT ''")

    k_cols = [r[1] for r in conn.execute("PRAGMA table_info(kasa_hareketleri)").fetchall()]
    if "satici_kodu" not in k_cols:
        conn.execute("ALTER TABLE kasa_hareketleri ADD COLUMN satici_kodu TEXT DEFAULT ''")

    bk_cols = [r[1] for r in conn.execute("PRAGMA table_info(banka_hareketleri)").fetchall()]
    if "satici_kodu" not in bk_cols:
        conn.execute("ALTER TABLE banka_hareketleri ADD COLUMN satici_kodu TEXT DEFAULT ''")

    cs_bordro_cols = [r[1] for r in conn.execute("PRAGMA table_info(cek_senet_bordrolar)").fetchall()]
    if "satici_kodu" not in cs_bordro_cols:
        conn.execute("ALTER TABLE cek_senet_bordrolar ADD COLUMN satici_kodu TEXT DEFAULT ''")

    # Zirve Finansman / Ticari Depo Takibi Kolonları
    stk_har_cols = [r[1] for r in conn.execute("PRAGMA table_info(stok_hareketleri)").fetchall()]
    if "depo_kodu" not in stk_har_cols:
        conn.execute("ALTER TABLE stok_hareketleri ADD COLUMN depo_kodu TEXT DEFAULT 'MERKEZ'")

    f_cols_all = [r[1] for r in conn.execute("PRAGMA table_info(faturalar)").fetchall()]
    if "depo_kodu" not in f_cols_all:
        conn.execute("ALTER TABLE faturalar ADD COLUMN depo_kodu TEXT DEFAULT 'MERKEZ'")

    fk_cols = [r[1] for r in conn.execute("PRAGMA table_info(fatura_kalemleri)").fetchall()]
    if "depo_kodu" not in fk_cols:
        conn.execute("ALTER TABLE fatura_kalemleri ADD COLUMN depo_kodu TEXT DEFAULT 'MERKEZ'")

    ir_cols_all = [r[1] for r in conn.execute("PRAGMA table_info(irsaliye_siparis)").fetchall()]
    if "depo_kodu" not in ir_cols_all:
        conn.execute("ALTER TABLE irsaliye_siparis ADD COLUMN depo_kodu TEXT DEFAULT 'MERKEZ'")
    if "hedef_depo_kodu" not in ir_cols_all:
        conn.execute("ALTER TABLE irsaliye_siparis ADD COLUMN hedef_depo_kodu TEXT DEFAULT ''")

    irk_cols = [r[1] for r in conn.execute("PRAGMA table_info(irsaliye_siparis_kalemleri)").fetchall()]
    if "depo_kodu" not in irk_cols:
        conn.execute("ALTER TABLE irsaliye_siparis_kalemleri ADD COLUMN depo_kodu TEXT DEFAULT 'MERKEZ'")
    if "hedef_depo_kodu" not in irk_cols:
        conn.execute("ALTER TABLE irsaliye_siparis_kalemleri ADD COLUMN hedef_depo_kodu TEXT DEFAULT ''")

    # Zirve Finansman / Ticari Seri No Takip Kolonu
    stk_cols = [r[1] for r in conn.execute("PRAGMA table_info(stok_kartlari)").fetchall()]
    if "seri_no_kullan" not in stk_cols:
        conn.execute("ALTER TABLE stok_kartlari ADD COLUMN seri_no_kullan INTEGER NOT NULL DEFAULT 0")

    # Zirve Finansman / Ticari Çoklu Birim ve Çevrim Katsayısı Kolonları
    if "birim_2" not in stk_cols:
        conn.execute("ALTER TABLE stok_kartlari ADD COLUMN birim_2 TEXT DEFAULT ''")
    if "birim_2_katsayi" not in stk_cols:
        conn.execute("ALTER TABLE stok_kartlari ADD COLUMN birim_2_katsayi REAL NOT NULL DEFAULT 1.0")
    if "birim_2_islem" not in stk_cols:
        conn.execute("ALTER TABLE stok_kartlari ADD COLUMN birim_2_islem TEXT DEFAULT '*'")
    if "birim_3" not in stk_cols:
        conn.execute("ALTER TABLE stok_kartlari ADD COLUMN birim_3 TEXT DEFAULT ''")
    if "birim_3_katsayi" not in stk_cols:
        conn.execute("ALTER TABLE stok_kartlari ADD COLUMN birim_3_katsayi REAL NOT NULL DEFAULT 1.0")
    if "birim_3_islem" not in stk_cols:
        conn.execute("ALTER TABLE stok_kartlari ADD COLUMN birim_3_islem TEXT DEFAULT '*'")
    if "satis_birimi_no" not in stk_cols:
        conn.execute("ALTER TABLE stok_kartlari ADD COLUMN satis_birimi_no INTEGER NOT NULL DEFAULT 1")
    if "alis_birimi_no" not in stk_cols:
        conn.execute("ALTER TABLE stok_kartlari ADD COLUMN alis_birimi_no INTEGER NOT NULL DEFAULT 1")
    # Zirve Masaüstü Demirbaş Modülü Ek Kolonları
    dmb_cols = [r[1] for r in conn.execute("PRAGMA table_info(demirbaslar)").fetchall()]
    if "sabit_kiymet_kodu" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN sabit_kiymet_kodu TEXT DEFAULT ''")
    if "alinan_cari_unvan" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN alinan_cari_unvan TEXT DEFAULT ''")
    if "alinan_vkn_tckn" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN alinan_vkn_tckn TEXT DEFAULT ''")
    if "alinan_cari_kod" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN alinan_cari_kod TEXT DEFAULT '320.01'")
    if "alis_kdv_hesap_kodu" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN alis_kdv_hesap_kodu TEXT DEFAULT '191.20'")
    if "onceki_birikmis_amortisman" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN onceki_birikmis_amortisman REAL NOT NULL DEFAULT 0.0")
    if "onceki_amortisman_yili" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN onceki_amortisman_yili INTEGER NOT NULL DEFAULT 0")
    if "satildi" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN satildi INTEGER NOT NULL DEFAULT 0")
    if "satis_tarihi" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN satis_tarihi TEXT DEFAULT ''")
    if "satis_fatura_no" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN satis_fatura_no TEXT DEFAULT ''")
    if "satis_bedeli" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN satis_bedeli REAL NOT NULL DEFAULT 0.0")
    if "satilan_cari_kod" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN satilan_cari_kod TEXT DEFAULT '120.01'")
    if "satis_kdv_hesap_kodu" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN satis_kdv_hesap_kodu TEXT DEFAULT '391.20'")
    if "satis_kar_hesap_kodu" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN satis_kar_hesap_kodu TEXT DEFAULT '679.01'")
    if "satis_zarar_hesap_kodu" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN satis_zarar_hesap_kodu TEXT DEFAULT '689.01'")
    if "binek_oto_mu" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN binek_oto_mu INTEGER NOT NULL DEFAULT 0")
    if "kist_amortisman" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN kist_amortisman INTEGER NOT NULL DEFAULT 0")
    if "otv_tutari" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN otv_tutari REAL NOT NULL DEFAULT 0.0")
    if "kdv_otv_maliyete_eklensin" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN kdv_otv_maliyete_eklensin INTEGER NOT NULL DEFAULT 1")
    if "amortismana_kkeg_eklensin" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN amortismana_kkeg_eklensin INTEGER NOT NULL DEFAULT 0")
    if "kkeg_hesap_kodu" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN kkeg_hesap_kodu TEXT DEFAULT '689.99'")
    if "kdv_otv_gider_kodu" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN kdv_otv_gider_kodu TEXT DEFAULT '770.90'")
    if "kdv_otv_kkeg_kodu" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN kdv_otv_kkeg_kodu TEXT DEFAULT '689.98'")
    if "yeniden_degerleme_orani" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN yeniden_degerleme_orani REAL NOT NULL DEFAULT 0.0")
    if "deger_artisi" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN deger_artisi REAL NOT NULL DEFAULT 0.0")
    if "amortisman_deger_artisi" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN amortisman_deger_artisi REAL NOT NULL DEFAULT 0.0")
    if "net_deger_artisi" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN net_deger_artisi REAL NOT NULL DEFAULT 0.0")
    if "deger_artis_fonu_kodu" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN deger_artis_fonu_kodu TEXT DEFAULT '522.01'")
    if "degerleme_vergisi_tutari" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN degerleme_vergisi_tutari REAL NOT NULL DEFAULT 0.0")
    if "iktisadi_kiymet_niteligi" not in dmb_cols:
        conn.execute("ALTER TABLE demirbaslar ADD COLUMN iktisadi_kiymet_niteligi TEXT DEFAULT 'AMORTİSMANA TABİ DİĞER İKTİSADİ KIYMETLER'")

    # Zirve Bordro 5746 / 4691 Ar-Ge Takip Kolonları
    per_cols = [r[1] for r in conn.execute("PRAGMA table_info(personeller)").fetchall()]
    if "kanun_no" not in per_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN kanun_no TEXT DEFAULT '05510'")
    if "arge_gv_kodu" not in per_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN arge_gv_kodu TEXT DEFAULT 'H'")
    if "sube_kodu" not in per_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN sube_kodu TEXT DEFAULT '01'")
    if "sube_adi" not in per_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN sube_adi TEXT DEFAULT 'Merkez Şube'")
    if "tahakkuk_sekli" not in per_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN tahakkuk_sekli TEXT DEFAULT 'BRUT'")
    if "personel_grubu" not in per_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN personel_grubu TEXT DEFAULT 'NORMAL'")
    if "otomatik_bes" not in per_cols:
        conn.execute("ALTER TABLE personeller ADD COLUMN otomatik_bes TEXT DEFAULT 'E'")

    brd_cols = [r[1] for r in conn.execute("PRAGMA table_info(bordrolar)").fetchall()]
    if "kanun_no" not in brd_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN kanun_no TEXT DEFAULT '05510'")
    if "arge_bolge_ici_gun" not in brd_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN arge_bolge_ici_gun INTEGER NOT NULL DEFAULT 0")
    if "arge_bolge_disi_gun" not in brd_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN arge_bolge_disi_gun INTEGER NOT NULL DEFAULT 0")
    if "arge_sgk_isveren_destegi" not in brd_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN arge_sgk_isveren_destegi REAL NOT NULL DEFAULT 0.0")
    if "arge_gv_terkin_tutari" not in brd_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN arge_gv_terkin_tutari REAL NOT NULL DEFAULT 0.0")
    if "arge_dv_istisna_tutari" not in brd_cols:
        conn.execute("ALTER TABLE bordrolar ADD COLUMN arge_dv_istisna_tutari REAL NOT NULL DEFAULT 0.0")

    # SMM Tabloları oluşturma güvencesi (mevcut DB'ler için)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS serbest_meslek_tanimlari (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        aktif_mi INTEGER NOT NULL DEFAULT 1,
        ucret_turu TEXT NOT NULL DEFAULT 'BRUT',
        ucret REAL NOT NULL DEFAULT 0.0,
        kdv_orani REAL NOT NULL DEFAULT 20.0,
        stopaj_orani REAL NOT NULL DEFAULT 20.0,
        kdv_tevkifat_kodu TEXT DEFAULT 'YOK',
        kdv_tevkifat_pay INTEGER NOT NULL DEFAULT 0,
        kdv_tevkifat_payda INTEGER NOT NULL DEFAULT 10,
        urun_hizmet_aciklama TEXT DEFAULT 'Mali Müşavirlik ve Muhasebe Hizmet Bedeli',
        istigal_konusu TEXT DEFAULT '',
        sozlesme_baslangic TEXT DEFAULT '',
        sozlesme_bitis TEXT DEFAULT '',
        aracilik_sozlesme_no TEXT DEFAULT '',
        masraf_merkezi TEXT DEFAULT '',
        sozlesme_seri_no TEXT DEFAULT 'SMM',
        sozlesme_sira_no TEXT DEFAULT '1',
        duzenleme_tarihi TEXT DEFAULT '',
        sozlesme_ucreti REAL NOT NULL DEFAULT 0.0,
        defter_turu TEXT NOT NULL DEFAULT 'BILANCO',
        muhasebe_fisi_kesilsin INTEGER NOT NULL DEFAULT 1,
        brut_ucret_hesap_kodu TEXT DEFAULT '770.02',
        kdv_hesap_kodu TEXT DEFAULT '191.20',
        net_ucret_hesap_kodu TEXT DEFAULT '320.01',
        stopaj_hesap_kodu TEXT DEFAULT '360.01',
        kdv_tevkifat_hesap_kodu TEXT DEFAULT '360.02',
        musavir_gelir_hesap_kodu TEXT DEFAULT '600.01',
        musavir_kdv_hesap_kodu TEXT DEFAULT '391.20',
        musavir_stopaj_hesap_kodu TEXT DEFAULT '193.01',
        guncelleme_tarihi TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(firma_id)
    );
    """)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS serbest_meslek_makbuzlari (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        makbuz_no TEXT NOT NULL,
        ettn TEXT DEFAULT '',
        makbuz_tarihi TEXT NOT NULL,
        aciklama TEXT DEFAULT '',
        ucret_turu TEXT NOT NULL DEFAULT 'BRUT',
        brut_ucret REAL NOT NULL DEFAULT 0.0,
        stopaj_orani REAL NOT NULL DEFAULT 20.0,
        stopaj_tutari REAL NOT NULL DEFAULT 0.0,
        kdv_orani REAL NOT NULL DEFAULT 20.0,
        hesaplanan_kdv REAL NOT NULL DEFAULT 0.0,
        kdv_tevkifat_kodu TEXT DEFAULT 'YOK',
        kdv_tevkifat_tutari REAL NOT NULL DEFAULT 0.0,
        net_kdv REAL NOT NULL DEFAULT 0.0,
        net_alinan REAL NOT NULL DEFAULT 0.0,
        toplam_tutar REAL NOT NULL DEFAULT 0.0,
        durum TEXT NOT NULL DEFAULT 'HAZIRLANDI',
        iptal_aciklamasi TEXT DEFAULT '',
        gonderim_tarihi TEXT DEFAULT '',
        entegre_edildi INTEGER NOT NULL DEFAULT 0,
        fis_id INTEGER DEFAULT NULL REFERENCES muhasebe_fisleri(id) ON DELETE SET NULL,
        isletme_kayit_id INTEGER DEFAULT NULL REFERENCES isletme_kayitlari(id) ON DELETE SET NULL,
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(firma_id, makbuz_no)
    );
    """)

    # Firma Bilgileri: Defter / Firma Modül Bilgileri ve Sayfalarda Görünsün kolonları
    f_cols = [r[1] for r in conn.execute("PRAGMA table_info(firmalar)").fetchall()]
    if "gorunsun_smm" not in f_cols:
        conn.execute("ALTER TABLE firmalar ADD COLUMN gorunsun_smm INTEGER NOT NULL DEFAULT 1")
    if "gorunsun_kira" not in f_cols:
        conn.execute("ALTER TABLE firmalar ADD COLUMN gorunsun_kira INTEGER NOT NULL DEFAULT 1")
    if "gorunsun_bordro" not in f_cols:
        conn.execute("ALTER TABLE firmalar ADD COLUMN gorunsun_bordro INTEGER NOT NULL DEFAULT 1")
    if "gorunsun_demirbas" not in f_cols:
        conn.execute("ALTER TABLE firmalar ADD COLUMN gorunsun_demirbas INTEGER NOT NULL DEFAULT 1")
    if "gorunsun_beyanname" not in f_cols:
        conn.execute("ALTER TABLE firmalar ADD COLUMN gorunsun_beyanname INTEGER NOT NULL DEFAULT 1")

    for col_name, col_def in [
        ("mukellef_turu", "TEXT DEFAULT 'TUZEL'"),
        ("sirket_turu", "TEXT DEFAULT 'LIMITED'"),
        ("ticaret_sicil_mudurlugu", "TEXT DEFAULT ''"),
        ("ticaret_sicil_no", "TEXT DEFAULT ''"),
        ("kurulus_tarihi", "TEXT DEFAULT ''"),
        ("sermaye", "REAL NOT NULL DEFAULT 0.0"),
        ("nace_kodu", "TEXT DEFAULT ''"),
        ("faaliyet_adi", "TEXT DEFAULT ''"),
        ("vergi_dairesi_kodu", "TEXT DEFAULT ''"),
        ("kep_adresi", "TEXT DEFAULT ''"),
        ("web_sitesi", "TEXT DEFAULT ''"),
        ("faks", "TEXT DEFAULT ''"),
        ("posta_kodu", "TEXT DEFAULT ''"),
        ("ulke", "TEXT DEFAULT 'TÜRKİYE'"),
        ("donem_baslangic", "TEXT DEFAULT '2026-01-01'"),
        ("donem_bitis", "TEXT DEFAULT '2026-12-31'"),
        ("kdv_donemi", "TEXT DEFAULT 'AYLIK'"),
        ("gecici_vergi_tabi", "INTEGER NOT NULL DEFAULT 1"),
        ("muhtasar_donemi", "TEXT DEFAULT 'AYLIK'"),
        ("e_defter_mukellefi", "INTEGER NOT NULL DEFAULT 0"),
        ("e_defter_baslangic", "TEXT DEFAULT ''"),
        ("varsayilan_kdv_orani", "REAL NOT NULL DEFAULT 20.0"),
        ("varsayilan_para_birimi", "TEXT DEFAULT 'TRY'"),
        ("stok_degerleme_yontemi", "TEXT DEFAULT 'AGIRLIKLI_ORTALAMA'"),
        ("sgk_unite_kodu", "TEXT DEFAULT ''"),
        ("sgk_isyeri_sira_no", "TEXT DEFAULT ''"),
        ("sgk_il_kodu", "TEXT DEFAULT ''"),
        ("sgk_ilce_kodu", "TEXT DEFAULT ''"),
        ("sgk_kontrol_no", "TEXT DEFAULT ''"),
        ("sgk_araci_kodu", "TEXT DEFAULT '000'"),
        ("sgk_tehlike_sinifi", "TEXT DEFAULT 'AZ_TEHLIKELI'"),
        ("sgk_iskolu_kodu", "TEXT DEFAULT ''"),
        ("iskur_no", "TEXT DEFAULT ''"),
        ("calisma_bakanligi_no", "TEXT DEFAULT ''"),
        ("efatura_mukellefi", "INTEGER NOT NULL DEFAULT 0"),
        ("efatura_senaryo", "TEXT DEFAULT 'TICARIFATURA'"),
        ("efatura_onek", "TEXT DEFAULT 'ZRV'"),
        ("earsiv_onek", "TEXT DEFAULT 'EAR'"),
        ("eirsaliye_mukellefi", "INTEGER NOT NULL DEFAULT 0"),
        ("eirsaliye_onek", "TEXT DEFAULT 'IRS'"),
        ("esmm_onek", "TEXT DEFAULT 'SMM'"),
        ("gib_kullanici_kodu", "TEXT DEFAULT ''"),
        ("ozel_entegrator", "TEXT DEFAULT 'PARDUS e-BELGE'"),
        ("yetkili_ad_soyad", "TEXT DEFAULT ''"),
        ("yetkili_tc", "TEXT DEFAULT ''"),
        ("yetkili_unvan", "TEXT DEFAULT ''"),
        ("yetkili_tel", "TEXT DEFAULT ''"),
        ("smmm_ad_soyad", "TEXT DEFAULT ''"),
        ("smmm_tc_vkn", "TEXT DEFAULT ''"),
        ("smmm_oda_sicil_no", "TEXT DEFAULT ''"),
        ("smmm_ruhsat_no", "TEXT DEFAULT ''"),
        ("smmm_sozlesme_no", "TEXT DEFAULT ''"),
        ("smmm_sozlesme_tarihi", "TEXT DEFAULT ''"),
        ("smmm_tel", "TEXT DEFAULT ''"),
        ("smmm_eposta", "TEXT DEFAULT ''"),
        ("banka_adi", "TEXT DEFAULT ''"),
        ("banka_sube", "TEXT DEFAULT ''"),
        ("iban", "TEXT DEFAULT ''"),
        ("notlar", "TEXT DEFAULT ''"),
    ]:
        if col_name not in f_cols:
            conn.execute(f"ALTER TABLE firmalar ADD COLUMN {col_name} {col_def}")

    conn.executescript("""
    CREATE TABLE IF NOT EXISTS firma_subeler (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        sube_kodu TEXT NOT NULL,
        sube_adi TEXT NOT NULL,
        merkez_mi INTEGER NOT NULL DEFAULT 0,
        vergi_dairesi TEXT DEFAULT '',
        sgk_sicil_no TEXT DEFAULT '',
        adres TEXT DEFAULT '',
        il TEXT DEFAULT '',
        ilce TEXT DEFAULT '',
        telefon TEXT DEFAULT '',
        yetkili TEXT DEFAULT '',
        aktif INTEGER NOT NULL DEFAULT 1,
        UNIQUE(firma_id, sube_kodu)
    );

    CREATE TABLE IF NOT EXISTS firma_ortaklar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        ad_soyad TEXT NOT NULL,
        tc_vkn TEXT DEFAULT '',
        gorevi TEXT DEFAULT 'Ortak',
        hisse_orani REAL NOT NULL DEFAULT 0.0,
        sermaye_payi REAL NOT NULL DEFAULT 0.0,
        adres TEXT DEFAULT '',
        telefon TEXT DEFAULT '',
        eposta TEXT DEFAULT '',
        giris_tarihi TEXT DEFAULT '',
        aktif INTEGER NOT NULL DEFAULT 1
    );

    CREATE TABLE IF NOT EXISTS firma_donemleri (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        yil INTEGER NOT NULL,
        baslangic_tarihi TEXT NOT NULL,
        bitis_tarihi TEXT NOT NULL,
        defter_turu TEXT NOT NULL DEFAULT 'BILANCO',
        kilitli INTEGER NOT NULL DEFAULT 0,
        devir_yapildi INTEGER NOT NULL DEFAULT 0,
        aciklama TEXT DEFAULT '',
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(firma_id, yil)
    );

    CREATE TABLE IF NOT EXISTS firma_belgeler (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        belge_turu TEXT NOT NULL,
        belge_no TEXT DEFAULT '',
        duzenleyen_kurum TEXT DEFAULT '',
        duzenleme_tarihi TEXT DEFAULT '',
        gecerlilik_bitis TEXT DEFAULT '',
        dosya_yolu TEXT DEFAULT '',
        aciklama TEXT DEFAULT '',
        aktif INTEGER NOT NULL DEFAULT 1,
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS muhasebe_fis_sablonlari (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        sablon_tipi TEXT NOT NULL DEFAULT 'HIZLI',
        ad TEXT NOT NULL,
        kategori TEXT DEFAULT '',
        fis_turu TEXT NOT NULL DEFAULT 'MAHSUP',
        varsayilan_aciklama TEXT DEFAULT '',
        kurallar_json TEXT NOT NULL DEFAULT '{}',
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS mali_tablo_dipnotlar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        tablo_kodu TEXT NOT NULL,
        dipnot_no INTEGER NOT NULL DEFAULT 1,
        tur TEXT NOT NULL DEFAULT 'DIPNOT',
        baslik TEXT NOT NULL DEFAULT '',
        icerik TEXT NOT NULL DEFAULT '',
        otomatik INTEGER NOT NULL DEFAULT 1,
        guncelleme_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS fatura_taksitler (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        fatura_id INTEGER NOT NULL REFERENCES faturalar(id) ON DELETE CASCADE,
        cari_id INTEGER REFERENCES cari_kartlar(id) ON DELETE SET NULL,
        taksit_no INTEGER NOT NULL DEFAULT 1,
        vade_tarihi TEXT NOT NULL,
        tutar REAL NOT NULL DEFAULT 0,
        odenen_tutar REAL NOT NULL DEFAULT 0,
        durum TEXT NOT NULL DEFAULT 'BEKLIYOR',
        odeme_tarihi TEXT DEFAULT '',
        odeme_kanali TEXT DEFAULT '',
        aciklama TEXT DEFAULT '',
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS gider_pusulalari (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        pusula_no TEXT NOT NULL,
        ettn TEXT DEFAULT '',
        tarih TEXT NOT NULL,
        cari_id INTEGER REFERENCES cari_kartlar(id) ON DELETE SET NULL,
        muhatap_ad_soyad TEXT NOT NULL,
        tc_kimlik_no TEXT NOT NULL DEFAULT '',
        adres TEXT DEFAULT '',
        islem_turu TEXT NOT NULL DEFAULT 'HIZMET', -- HIZMET, HURDA, TELIF, MAL, DIGER
        aciklama TEXT NOT NULL DEFAULT '',
        brut_tutar REAL NOT NULL DEFAULT 0.0,
        stopaj_orani REAL NOT NULL DEFAULT 10.0,
        stopaj_tutari REAL NOT NULL DEFAULT 0.0,
        kdv_orani REAL NOT NULL DEFAULT 0.0,
        kdv_tutari REAL NOT NULL DEFAULT 0.0,
        kdv_tevkifat_orani REAL NOT NULL DEFAULT 0.0,
        kdv_tevkifat_tutari REAL NOT NULL DEFAULT 0.0,
        net_tutar REAL NOT NULL DEFAULT 0.0,
        odeme_sekli TEXT NOT NULL DEFAULT 'NAKIT', -- NAKIT, BANKA, CARI
        kasa_id INTEGER DEFAULT NULL REFERENCES kasa_kartlari(id) ON DELETE SET NULL,
        banka_id INTEGER DEFAULT NULL REFERENCES banka_kartlari(id) ON DELETE SET NULL,
        entegre_edildi INTEGER NOT NULL DEFAULT 0,
        fis_id INTEGER DEFAULT NULL REFERENCES muhasebe_fisleri(id) ON DELETE SET NULL,
        isletme_kayit_id INTEGER DEFAULT NULL REFERENCES isletme_kayitlari(id) ON DELETE SET NULL,
        durum TEXT NOT NULL DEFAULT 'ONAYLANDI',
        iptal_aciklamasi TEXT DEFAULT '',
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(firma_id, pusula_no)
    );

    CREATE TABLE IF NOT EXISTS mustahsil_makbuzlari (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        makbuz_no TEXT NOT NULL,
        ettn TEXT DEFAULT '',
        tarih TEXT NOT NULL,
        cari_id INTEGER REFERENCES cari_kartlar(id) ON DELETE SET NULL,
        ciftci_ad_soyad TEXT NOT NULL,
        tc_kimlik_no TEXT NOT NULL DEFAULT '',
        ciftci_kayit_no TEXT DEFAULT '', -- ÇKS No
        adres TEXT DEFAULT '',
        urun_kodu TEXT DEFAULT '',
        urun_adi TEXT NOT NULL,
        miktar REAL NOT NULL DEFAULT 1.0,
        birim TEXT NOT NULL DEFAULT 'Kg',
        birim_fiyat REAL NOT NULL DEFAULT 0.0,
        brut_tutar REAL NOT NULL DEFAULT 0.0,
        gv_stopaj_orani REAL NOT NULL DEFAULT 2.0, -- Ticaret Borsası tescilli: %1 Hayvansal/%2 Zirai, tescilsiz: %2 Hayvansal/%4 Zirai
        gv_stopaj_tutari REAL NOT NULL DEFAULT 0.0,
        bagkur_kesinti_orani REAL NOT NULL DEFAULT 2.0, -- SGK Bağkur primi kesintisi
        bagkur_tutari REAL NOT NULL DEFAULT 0.0,
        borsa_tescil_orani REAL NOT NULL DEFAULT 0.0, -- Ticaret Borsası Payı/Mera Fonu
        borsa_tutari REAL NOT NULL DEFAULT 0.0,
        net_odenen REAL NOT NULL DEFAULT 0.0,
        borsa_tescilli INTEGER NOT NULL DEFAULT 1,
        odeme_sekli TEXT NOT NULL DEFAULT 'NAKIT', -- NAKIT, BANKA, CARI
        kasa_id INTEGER DEFAULT NULL REFERENCES kasa_kartlari(id) ON DELETE SET NULL,
        banka_id INTEGER DEFAULT NULL REFERENCES banka_kartlari(id) ON DELETE SET NULL,
        entegre_edildi INTEGER NOT NULL DEFAULT 0,
        fis_id INTEGER DEFAULT NULL REFERENCES muhasebe_fisleri(id) ON DELETE SET NULL,
        isletme_kayit_id INTEGER DEFAULT NULL REFERENCES isletme_kayitlari(id) ON DELETE SET NULL,
        durum TEXT NOT NULL DEFAULT 'ONAYLANDI',
        iptal_aciklamasi TEXT DEFAULT '',
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(firma_id, makbuz_no)
    );
    """)

    # serbest_meslek_makbuzlari tablosuna cari_id ve makbuz_yonu sütunları ekle
    smm_cols = [r[1] for r in conn.execute("PRAGMA table_info(serbest_meslek_makbuzlari)").fetchall()]
    if "cari_id" not in smm_cols:
        conn.execute("ALTER TABLE serbest_meslek_makbuzlari ADD COLUMN cari_id INTEGER REFERENCES cari_kartlar(id) ON DELETE SET NULL")
    if "makbuz_yonu" not in smm_cols:
        conn.execute("ALTER TABLE serbest_meslek_makbuzlari ADD COLUMN makbuz_yonu TEXT NOT NULL DEFAULT 'GELEN'")  # GELEN veya GIDEN
    if "odeme_sekli" not in smm_cols:
        conn.execute("ALTER TABLE serbest_meslek_makbuzlari ADD COLUMN odeme_sekli TEXT NOT NULL DEFAULT 'KASA'")
    if "kasa_id" not in smm_cols:
        conn.execute("ALTER TABLE serbest_meslek_makbuzlari ADD COLUMN kasa_id INTEGER DEFAULT NULL")
    if "banka_id" not in smm_cols:
        conn.execute("ALTER TABLE serbest_meslek_makbuzlari ADD COLUMN banka_id INTEGER DEFAULT NULL")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS ajanda_notlar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        baslik TEXT NOT NULL,
        icerik TEXT NOT NULL DEFAULT '',
        oncelik TEXT NOT NULL DEFAULT 'NORMAL',
        kategori TEXT NOT NULL DEFAULT 'GENEL',
        hatirlatma_tarihi TEXT DEFAULT '',
        tamamlandi INTEGER NOT NULL DEFAULT 0,
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
        guncelleme_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    # -------------------------------------------------------------
    # KULLANICI YETKİ VE GÜVENLİK SİSTEMİ (Resmi Zirve / Pardus Standartları)
    # -------------------------------------------------------------
    conn.execute("""
    CREATE TABLE IF NOT EXISTS kullanicilar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kullanici_kodu TEXT NOT NULL UNIQUE,
        kullanici_adi TEXT NOT NULL,
        sifre TEXT NOT NULL DEFAULT '',
        rol TEXT NOT NULL DEFAULT 'KULLANICI', -- ADMIN, KULLANICI, KISITLI
        varsayilan_depo TEXT DEFAULT '',
        varsayilan_sube TEXT DEFAULT '',
        stok_tutari_gorunmesin INTEGER NOT NULL DEFAULT 0, -- 1: Evet, 0: Hayır
        sadece_kendi_evraklari INTEGER NOT NULL DEFAULT 0, -- 1: E, 0: H
        giriste_liste_bos INTEGER NOT NULL DEFAULT 0,      -- 1: Evet, 0: Hayır
        aktif INTEGER NOT NULL DEFAULT 1,
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS kullanici_yasakli_firmalar (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kullanici_kodu TEXT NOT NULL,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        UNIQUE(kullanici_kodu, firma_id)
    );
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS kullanici_modul_yetkileri (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kullanici_kodu TEXT NOT NULL,
        firma_id INTEGER DEFAULT NULL REFERENCES firmalar(id) ON DELETE CASCADE, -- NULL ise tüm firmalar
        modul_key TEXT NOT NULL, -- cari, stok, fatura, kasa, banka, vb. Veya 'GENEL'
        islem_turu TEXT NOT NULL DEFAULT 'GENEL', -- GENEL, YENI_KAYIT, DEGISTIRME, SILME, GORUNTULEME
        yetki_seviyesi TEXT NOT NULL DEFAULT 'TAM', -- TAM, KAYIT, GORUNTULEME, ENGELLE
        UNIQUE(kullanici_kodu, firma_id, modul_key, islem_turu)
    );
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS kullanici_cari_yetkileri (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kullanici_kodu TEXT NOT NULL,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        cari_tipi TEXT NOT NULL, -- MUSTERI, SATICI, PERSONEL, DIGER
        izin INTEGER NOT NULL DEFAULT 1, -- 1: Görebilir, 0: Gizli
        UNIQUE(kullanici_kodu, firma_id, cari_tipi)
    );
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS kullanici_kasa_yetkileri (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kullanici_kodu TEXT NOT NULL,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        kasa_id INTEGER NOT NULL REFERENCES kasa_kartlari(id) ON DELETE CASCADE,
        izin INTEGER NOT NULL DEFAULT 1, -- 1: E, 0: H
        UNIQUE(kullanici_kodu, firma_id, kasa_id)
    );
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS kullanici_banka_yetkileri (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        kullanici_kodu TEXT NOT NULL,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        banka_id INTEGER NOT NULL REFERENCES banka_kartlari(id) ON DELETE CASCADE,
        izin INTEGER NOT NULL DEFAULT 1, -- 1: E, 0: H
        UNIQUE(kullanici_kodu, firma_id, banka_id)
    );
    """)

    # --- HIZLI SATIŞ (POS) ENTEGRASYON TABLOLARI ---
    conn.execute("""
    CREATE TABLE IF NOT EXISTS pos_entegrasyon_ayarlari (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        aktif INTEGER NOT NULL DEFAULT 0, -- 1: Entegrasyon Etkin, 0: Devre Dışı
        pos_uygulama_yolu TEXT DEFAULT '/home/efrail/Projeler/pardushizlisatis',
        sunucu_port INTEGER NOT NULL DEFAULT 5858,
        api_anahtari TEXT DEFAULT 'pardus-pos-secret-token',
        otomatik_fatura_kesilsin INTEGER NOT NULL DEFAULT 1,
        varsayilan_kasa_kodu TEXT DEFAULT '100.01',
        varsayilan_pos_banka_kodu TEXT DEFAULT '108.01',
        varsayilan_pesin_cari_kod TEXT DEFAULT '120.PERAKENDE',
        otomatik_stok_dusulsun INTEGER NOT NULL DEFAULT 1,
        son_senkronizasyon_zamani TEXT DEFAULT '',
        UNIQUE(firma_id)
    );
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS pos_sync_kuyrugu (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        olay_tipi TEXT NOT NULL, -- URUN_GUNCELLE, FIYAT_GUNCELLE, STOK_GUNCELLE, SILINDI
        tablo_adi TEXT NOT NULL, -- stok_kartlari vb.
        kayit_id INTEGER NOT NULL,
        veri_json TEXT NOT NULL,
        durum TEXT NOT NULL DEFAULT 'BEKLIYOR', -- BEKLIYOR, ILETILDI, HATA
        hata_mesaji TEXT DEFAULT '',
        olusturma_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
        gonderim_zamani TEXT DEFAULT ''
    );
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS pos_gelen_fisler (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        pos_fis_id TEXT NOT NULL, -- POS tarafındaki yerel fiş ID/UUID
        pos_kasa_kodu TEXT DEFAULT 'KASA-1',
        fis_no TEXT NOT NULL,
        tarih TEXT NOT NULL,
        odeme_turu TEXT NOT NULL, -- NAKIT, KREDI_KARTI, VERESIYE, PARCALI
        toplam_tutar REAL NOT NULL DEFAULT 0.0,
        nakit_tutar REAL NOT NULL DEFAULT 0.0,
        kart_tutar REAL NOT NULL DEFAULT 0.0,
        veresiye_tutar REAL NOT NULL DEFAULT 0.0,
        musteri_adi TEXT DEFAULT '',
        kalemler_json TEXT NOT NULL,
        fatura_id INTEGER DEFAULT NULL REFERENCES faturalar(id) ON DELETE SET NULL,
        muhasebe_fis_id INTEGER DEFAULT NULL REFERENCES muhasebe_fisleri(id) ON DELETE SET NULL,
        isletme_kayit_id INTEGER DEFAULT NULL REFERENCES isletme_kayitlari(id) ON DELETE SET NULL,
        muhasebelesti INTEGER NOT NULL DEFAULT 0,
        islem_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(firma_id, pos_fis_id)
    );
    """)

    # --- DÖVİZ KURLARI VE TCMB ENTEGRASYON TABLOSU (Logo/Zirve/Mikro Kur Tablosu) ---
    conn.execute("""
    CREATE TABLE IF NOT EXISTS doviz_kurlari (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tarih TEXT NOT NULL, -- YYYY-MM-DD
        doviz_kodu TEXT NOT NULL, -- USD, EUR, GBP, CHF, vb.
        doviz_alis REAL NOT NULL DEFAULT 1.0,
        doviz_satis REAL NOT NULL DEFAULT 1.0,
        efektif_alis REAL NOT NULL DEFAULT 1.0,
        efektif_satis REAL NOT NULL DEFAULT 1.0,
        kaynak TEXT DEFAULT 'TCMB',
        kayit_zamani TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(tarih, doviz_kodu)
    );
    """)

    # --- BA / BS MUTABAKAT VE BİLDİRİM TABLOLARI (VUK 396) ---
    conn.execute("""
    CREATE TABLE IF NOT EXISTS ba_bs_bildirimleri (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        firma_id INTEGER NOT NULL REFERENCES firmalar(id) ON DELETE CASCADE,
        donem_yil INTEGER NOT NULL,
        donem_ay INTEGER NOT NULL,
        form_turu TEXT NOT NULL, -- BA (Alış) veya BS (Satış)
        limit_tutar REAL NOT NULL DEFAULT 5000.0, -- VUK Haddi (5.000 TL)
        toplam_belge_sayisi INTEGER NOT NULL DEFAULT 0,
        toplam_matrah REAL NOT NULL DEFAULT 0.0,
        durum TEXT DEFAULT 'TASLAK', -- TASLAK, MUTABIK, ONAYLANDI, GIB_GONDERILDI
        olusturma_tarihi TEXT DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(firma_id, donem_yil, donem_ay, form_turu)
    );
    """)

    conn.execute("""
    CREATE TABLE IF NOT EXISTS ba_bs_satirlari (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bildirim_id INTEGER NOT NULL REFERENCES ba_bs_bildirimleri(id) ON DELETE CASCADE,
        cari_id INTEGER DEFAULT NULL REFERENCES cari_kartlar(id) ON DELETE SET NULL,
        vergi_tc_no TEXT NOT NULL,
        unvan TEXT NOT NULL,
        ulke_kodu TEXT DEFAULT 'TR',
        belge_sayisi INTEGER NOT NULL DEFAULT 1,
        toplam_tutar REAL NOT NULL DEFAULT 0.0,
        mutabakat_durumu TEXT DEFAULT 'BEKLIYOR', -- BEKLIYOR, MUTABIK, FARK_VAR
        notlar TEXT DEFAULT ''
    );
    """)

    conn.commit()



