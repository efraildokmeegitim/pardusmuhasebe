"""İlk kurulumda meslek lisesi ders uygulamaları için örnek Bilanço ve İşletme Defteri firmalarını yükler."""

from zirvepardus.db.repository import Repository


def _ensure_ornek_personeller(repo: Repository, firma_id: int) -> None:
    """01_YILDIZ firması için PER-003..PER-012 arası ek örnek personelleri idempotent olarak ekler."""
    mevcut = {str(p.get("sicil_no") or "") for p in repo.list_personeller(firma_id)}
    ek_personeller = [
        ("PER-003", "33344455502", "AHMET KAYA", "Kıdemli Muhasebe Uzmanı", "2023-05-02", 42500.0, "EVLI", 2, "Finans / Muhasebe", "NORMAL", 1, 0, "05510", "", 1, "770.01"),
        ("PER-004", "44455566604", "ZEYNEP ARSLAN", "İK Uzmanı", "2024-01-15", 38000.0, "BEKAR", 0, "İnsan Kaynakları", "NORMAL", 1, 0, "05510", "", 1, "770.01"),
        ("PER-005", "55566677706", "MUSTAFA ÇELİK", "Yazılım Geliştirici", "2023-09-01", 55000.0, "EVLI", 1, "AR-GE / Bilgi İşlem", "NORMAL", 1, 0, "05746", "", 1, "750.01"),
        ("PER-006", "66677788808", "FATMA ŞAHİN", "Müşteri Temsilcisi", "2025-02-10", 28500.0, "BEKAR", 0, "Pazarlama / Satış", "NORMAL", 1, 0, "05510", "", 1, "760.01"),
        ("PER-007", "77788899910", "EMRE YILDIZ", "Teknik Destek Uzmanı", "2026-12-01", 31000.0, "BEKAR", 0, "Üretim", "NORMAL", 1, 0, "05510", "", 1, "730.01"),
        ("PER-008", "88899900012", "ELİF ÖZTÜRK", "Yönetici Asistanı", "2024-08-19", 29500.0, "EVLI", 0, "Genel Yönetim", "NORMAL", 1, 0, "05510", "", 1, "770.01"),
        ("PER-009", "99900011114", "HAKAN AYDIN", "Depo Sorumlusu", "2025-04-07", 26005.50, "EVLI", 2, "Üretim", "NORMAL", 1, 1, "05510", "", 1, "730.01"),
        ("PER-010", "10101010116", "SEMA KOÇ", "Finansal Analist", "2023-11-13", 44000.0, "BEKAR", 0, "Finans / Muhasebe", "NORMAL", 1, 0, "05510", "", 1, "770.01"),
        ("PER-011", "12121212118", "BURAK DEMİRCİ", "Saha Satış Uzmanı", "2024-04-01", 30000.0, "BEKAR", 0, "Pazarlama / Satış", "NORMAL", 1, 0, "05510", "2026-12-10", 0, "760.01"),
        ("PER-012", "13131313120", "KEMAL ÖZKAN", "İdari İşler Danışmanı", "2022-07-04", 34000.0, "EVLI", 1, "Genel Yönetim", "EMEKLİ", 0, 0, "00000", "", 1, "770.01"),
    ]
    for (
        sicil, tc, ad_soyad, gorev, giris, brut, medeni, cocuk, dep, statu, t5510, asgari, kanun, cikis, aktif, hesap
    ) in ek_personeller:
        if sicil in mevcut:
            continue
        pid = repo.upsert_personel(
            firma_id,
            sicil,
            tc,
            ad_soyad,
            gorev,
            giris,
            brut,
            medeni,
            cocuk,
            departman=dep,
            sgk_statu=statu,
            tesvik_5510=t5510,
            asgari_ucretli=asgari,
            kanun_no=kanun,
            isten_cikis_tarihi=cikis,
            gider_hesap_kodu=hesap,
            aktif=aktif,
        )
        repo.hesapla_ve_kaydet_bordro(firma_id, pid, 1, 2026, 30, 0.0, entegre_et=False)


def ensure_seed_data(repo: Repository) -> None:
    """Veritabanında hiç firma yoksa iki adet öğretici örnek firma oluşturur."""
    firmalar = repo.list_firmalar()
    if firmalar:
        for f_row in firmalar:
            if str(f_row.get("kisa_kod") or "") == "01_YILDIZ" and len(repo.list_personeller(int(f_row["id"]))) < 12:
                _ensure_ornek_personeller(repo, int(f_row["id"]))
        return

    # 1. ÖRNEK FİRMA: 1. SINIF TACİR - BİLANÇO ESASI (ÖN MUHASEBE + GENEL MUHASEBE)
    f1 = repo.create_firma(
        kisa_kod="01_YILDIZ",
        unvan="YILDIZ BİLİŞİM VE OFİS SİSTEMLERİ TİC. LTD. ŞTİ.",
        donem_yili=2026,
        defter_turu="BILANCO",
        vergi_dairesi="CUMHURİYET",
        vergi_no="9876543210",
        adres="Atatürk Bulvarı No: 42 Kat: 2",
        il="ANKARA",
        ilce="ÇANKAYA",
        telefon="0312 444 00 00",
        hazir_alt_hesaplar=True,
    )

    # Açılış Fişi (Genel Muhasebe) + Kasa/Banka açılış bakiyeleri
    repo.save_muhasebe_fisi(
        firma_id=f1,
        fis_turu="ACILIS",
        tarih="2026-01-01",
        aciklama="2026 Dönem Başı Açılış Bilançosu Kaydı",
        satirlar=[
            {"hesap_kodu": "100.01", "evrak_no": "ACILIS-1", "belge_turu": "DG", "aciklama": "Dönem Başı Kasa Mevcudu", "borc": 150000.0, "alacak": 0.0},
            {"hesap_kodu": "102.01", "evrak_no": "ACILIS-1", "belge_turu": "DG", "aciklama": "Ziraat Bankası Ticari Mevduat", "borc": 350000.0, "alacak": 0.0},
            {"hesap_kodu": "255.01", "evrak_no": "ACILIS-1", "belge_turu": "DG", "aciklama": "Büro Demirbaşları", "borc": 100000.0, "alacak": 0.0},
            {"hesap_kodu": "500.01", "evrak_no": "ACILIS-1", "belge_turu": "DG", "aciklama": "Kuruluş Sermayesi", "borc": 0.0, "alacak": 600000.0},
        ],
    )
    kasa1 = repo.list_kasalar(f1)[0]["id"]
    banka1 = repo.list_bankalar(f1)[0]["id"]
    repo.save_kasa_hareketi(f1, kasa1, "2026-01-01", "ACL-001", "GIRIS", 150000.0, "Dönem Başı Kasa Devri", entegre_et=False)
    repo.save_banka_hareketi(f1, banka1, "2026-01-01", "ACL-B01", "YATIRILAN", 350000.0, "Dönem Başı Banka Devri", entegre_et=False)

    # Cari Kartlar
    c_satici = repo.upsert_cari(
        f1, "SAT-001", "TEKNOPARK BİLGİSAYAR DAĞITIM A.Ş.", "SATICI", "ULUS", "1112223334", "0312 310 10 10", "Ulus / Ankara", 500000.0, "320.01"
    )
    c_alici = repo.upsert_cari(
        f1, "ALC-001", "ANADOLU EĞİTİM KURUMLARI LTD. ŞTİ.", "ALICI", "ÇANKAYA", "5556667778", "0312 420 20 20", "Kızılay / Ankara", 300000.0, "120.01"
    )
    repo.upsert_cari(
        f1, "ALC-002", "BAŞKENT MÜHENDİSLİK SAN. TİC. A.Ş.", "ALICI_SATICI", "OSTİM", "4443332221", "0312 385 00 00", "Ostim / Ankara", 250000.0, "120.01"
    )

    # Stok Kartları
    s_laptop = repo.upsert_stok(
        f1, "STK-001", "Pardus Uyumlu Dizüstü Bilgisayar i5 16GB", "8690001000012", "Adet", 18000.0, 24500.0, 20.0, 5.0
    )
    s_yazici = repo.upsert_stok(
        f1, "STK-002", "Lazer Çok Fonksiyonlu Ofis Yazıcısı", "8690001000029", "Adet", 6500.0, 9200.0, 20.0, 3.0
    )
    s_kagit = repo.upsert_stok(
        f1, "STK-003", "A4 Fotokopi Kağıdı (1 Koli / 5 Paket)", "8690001000036", "Koli", 480.0, 680.0, 10.0, 10.0, "Merkez Depo", "153.10", "600.10"
    )

    # Alış Faturası (Otomatik 153 + 191 / 320 entegrasyonlu)
    repo.save_fatura(
        firma_id=f1,
        fatura_no="TKP2026000145",
        fatura_turu="ALIS",
        tarih="2026-01-10",
        vade_tarihi="2026-02-10",
        cari_id=c_satici,
        senaryo="TICARIFATURA",
        odeme_tipi="ACIK",
        aciklama="Ocak Ayı Bilgisayar ve Yazıcı Mal Alımı",
        kalemler=[
            {"stok_id": s_laptop, "stok_kodu": "STK-001", "stok_adi": "Pardus Uyumlu Dizüstü Bilgisayar i5 16GB", "miktar": 10, "birim": "Adet", "birim_fiyat": 18000.0, "kdv_orani": 20.0},
            {"stok_id": s_yazici, "stok_kodu": "STK-002", "stok_adi": "Lazer Çok Fonksiyonlu Ofis Yazıcısı", "miktar": 5, "birim": "Adet", "birim_fiyat": 6500.0, "kdv_orani": 20.0},
            {"stok_id": s_kagit, "stok_kodu": "STK-003", "stok_adi": "A4 Fotokopi Kağıdı (1 Koli / 5 Paket)", "miktar": 20, "birim": "Koli", "birim_fiyat": 480.0, "kdv_orani": 10.0},
        ],
        entegre_et=True,
    )

    # Satış Faturası (Otomatik 120 / 600 + 391 entegrasyonlu)
    repo.save_fatura(
        firma_id=f1,
        fatura_no="ZRV2026000001",
        fatura_turu="SATIS",
        tarih="2026-01-18",
        vade_tarihi="2026-02-18",
        cari_id=c_alici,
        senaryo="TICARIFATURA",
        odeme_tipi="ACIK",
        aciklama="Bilgisayar Laboratuvarı Donanım Satışı",
        kalemler=[
            {"stok_id": s_laptop, "stok_kodu": "STK-001", "stok_adi": "Pardus Uyumlu Dizüstü Bilgisayar i5 16GB", "miktar": 6, "birim": "Adet", "birim_fiyat": 24500.0, "kdv_orani": 20.0},
            {"stok_id": s_yazici, "stok_kodu": "STK-002", "stok_adi": "Lazer Çok Fonksiyonlu Ofis Yazıcısı", "miktar": 2, "birim": "Adet", "birim_fiyat": 9200.0, "kdv_orani": 20.0},
        ],
        entegre_et=True,
    )

    # Kasa Tahsilat, Banka Havale, Çek, Gider, Demirbaş ve Personel Bordrosu
    repo.save_kasa_hareketi(f1, kasa1, "2026-01-20", "THS-001", "GIRIS", 50000.0, "Anadolu Eğitim Nakit Tahsilat", cari_id=c_alici, entegre_et=True)
    repo.save_banka_hareketi(f1, banka1, "2026-01-22", "DK-1042", "GIDEN_HAVALE", 100000.0, "Teknopark A.Ş. Cari Hesap EFT Ödemesi", cari_id=c_satici, entegre_et=True)
    repo.save_cek_senet(f1, "CEK-2026-01", "MUSTERI_CEKI", "2026-01-24", "2026-03-15", "7845120", "İŞ BANKASI", "ANADOLU EĞİTİM LTD.", c_alici, 75000.0, "Müşteri Çeki Alındı", entegre_et=True)
    repo.save_gelir_gider(f1, "2026-01-25", "ELK-202601", "GIDER", "Elektrik ve İnternet Faturası", "Ocak 2026 Ofis Elektrik + Fiber İnternet", "BANKA", "770.20", 20.0, 4500.0, entegre_et=True)

    repo.save_demirbas(f1, "DMB-001", "Sunucu Kabini ve Depolama Ünitesi", "2026-01-05", "DMB202601", 100000.0, 20.0, 5, "NORMAL", "255.01")
    p1 = repo.upsert_personel(
        f1, "PER-001", "12345678902", "AYŞE YILMAZ", "Ön Muhasebe Sorumlusu", "2024-03-15", 35000.0,
        "EVLI", 1, departman="Genel Yönetim", sgk_statu="NORMAL", tesvik_5510=1,
        banka_adi="İŞ BANKASI", iban="TR330006400000112233445566", telefon="0532 555 1020",
        email="ayse.yilmaz@pardus.org.tr", gider_hesap_kodu="770.01",
    )
    p2 = repo.upsert_personel(
        f1, "PER-002", "98765432104", "MEHMET DEMİR", "Pazarlama ve Satış Temsilcisi", "2025-01-10", 26005.50,
        "BEKAR", 0, departman="Pazarlama / Satış", sgk_statu="NORMAL", tesvik_5510=1, asgari_ucretli=1,
        banka_adi="GARANTİ BBVA", iban="TR120006200000012345678901", telefon="0542 444 3040",
        email="mehmet.demir@pardus.org.tr", gider_hesap_kodu="760.01",
    )
    repo.hesapla_ve_kaydet_bordro(f1, p1, 1, 2026, 30, 0.0, entegre_et=True)
    repo.hesapla_ve_kaydet_bordro(f1, p2, 1, 2026, 30, 0.0, entegre_et=True)
    _ensure_ornek_personeller(repo, f1)

    # Bekleyen örnek sipariş (öğrencinin tek tuşla faturalandırabilmesi için)
    repo.save_irsaliye_siparis(
        f1,
        "SIP-2026-001",
        "SIPARIS_ALINAN",
        "2026-01-27",
        c_alici,
        [{"stok_id": s_kagit, "stok_kodu": "STK-003", "stok_adi": "A4 Fotokopi Kağıdı (1 Koli / 5 Paket)", "miktar": 10, "birim": "Koli", "birim_fiyat": 680.0, "kdv_orani": 10.0}],
        "Şubat teslimatlı kırtasiye siparişi",
    )

    # Örnek Gayrimenkul Kaydı (Zirve Yenilenen Kira Entegrasyonu)
    repo.upsert_gayrimenkul(
        firma_id=f1,
        kod="GM-001",
        aciklama="Merkez Ofis ve İdare Binası",
        kira_baslangic="2026-01-01",
        kira_bitis="2026-12-31",
        kira_ucreti=25000.0,
        kira_suresi="AYLIK",
        ucret_turu="NET",
        stopaj_orani=20.0,
        adres="Teknoloji Vadisi No: 42 Çankaya / ANKARA",
        isyeri_adres_no="1234567890",
        masraf_merkezi="GENEL YÖNETİM",
        muhasebe_fisi_kesilsin=True,
        brut_hesap_kodu="770.03",
        stopaj_hesap_kodu="360.01",
        net_hesap_kodu="102.01",
        mal_sahibi_ad_soyad="KEMAL ARSLAN",
        mal_sahibi_vkn_tckn="18392019482",
        mal_sahibi_iban="TR560006200000098765432101",
        mal_sahibi_telefon="0533 111 2233",
        odeme_notlari="Her ayın 5'inde bankadan havale ile ödenecektir.",
    )
    repo.create_kira_tahakkuklari(f1, yil=2026, tahakkuk_gunu=5, ay=1)


    # 2. ÖRNEK FİRMA: 2. SINIF TACİR - İŞLETME DEFTERİ (DEFTER-BEYAN SİSTEMİ)
    f2 = repo.create_firma(
        kisa_kod="02_ISLETME",
        unvan="ÖZDEMİR KIRTASİYE VE KİTAPEVİ - AHMET ÖZDEMİR",
        donem_yili=2026,
        defter_turu="ISLETME",
        vergi_dairesi="SEĞMENLER",
        tc_kimlik_no="24681357902",
        vergi_no="2468135790",
        adres="Okullar Caddesi No: 15",
        il="ANKARA",
        ilce="KEÇİÖREN",
        telefon="0312 350 40 50",
        donem_basi_emtia=45000.0,
        donem_sonu_emtia=52000.0,
        hazir_alt_hesaplar=True,
    )

    repo.save_isletme_kaydi(
        f2, "GIDER", "2026-01-05", "2026-01-05", "ALS-00112", "FT", "GD-10", "MAL_ALIS",
        "Ülker Kırtasiye Toptan Dağıtım", "Defter, Kalem ve Okul Çantası Mal Alışı", 10.0, 68000.0
    )
    repo.save_isletme_kaydi(
        f2, "GIDER", "2026-01-12", "2026-01-12", "ALS-00198", "FT", "GD-20", "MAL_ALIS",
        "OfisTek Sarf Malzemeleri", "Toner ve Kartuş Ticari Mal Alışı", 20.0, 22000.0
    )
    repo.save_isletme_kaydi(
        f2, "GIDER", "2026-01-20", "2026-01-20", "FTR-8841", "FT", "MS-20", "GIDER",
        "Başkent Elektrik / Türk Telekom", "Ocak Ayı Dükkân Elektrik, Isınma ve İnternet", 20.0, 3800.0
    )
    repo.save_isletme_kaydi(
        f2, "GIDER", "2026-01-28", "2026-01-28", "KIRA-01", "MK", "MS-KR", "GIDER",
        "Mehmet Kaya (İşyeri Sahibi)", "Ocak 2026 İşyeri Brüt Kira Gideri", 0.0, 15000.0
    )

    repo.save_isletme_kaydi(
        f2, "GELIR", "2026-01-14", "2026-01-14", "Z-00014", "PSF", "GL-10", "MAL_SATIS",
        "Muhtelif Müşteriler (ÖKC Z Raporu)", "Kırtasiye ve Kitap Perakende Satış Hasılatı", 10.0, 84000.0
    )
    repo.save_isletme_kaydi(
        f2, "GELIR", "2026-01-22", "2026-01-22", "EAR-202601", "EF", "GL-20", "MAL_SATIS",
        "Atatürk Mesleki ve Teknik Anadolu Lisesi", "Toner ve Büro Malzemesi Satışı", 20.0, 36000.0
    )
    repo.save_isletme_kaydi(
        f2, "GELIR", "2026-01-29", "2026-01-29", "Z-00029", "PSF", "HZ-20", "HIZMET_GELIR",
        "Muhtelif Müşteriler", "Fotokopi, Spiral Ciltleme ve Baskı Hizmet Geliri", 20.0, 14500.0
    )

    # GİB e-BELGE ENTEGRASYONU (EXPRESS AKTARIM) DEMO VERİLERİ
    # SMMM Ayarları ve e-Beyanname Şifreleri (F10 / F8)
    repo.save_smmm_ayarlar({
        "vkn_tckn": "39201948512",
        "ad_soyad": "AHMET METİN YILMAZ",
        "unvan": "SERBEST MUHASEBECİ MALİ MÜŞAVİR",
        "vergi_dairesi": "ÇANKAYA",
        "telefon": "0532 999 88 77",
        "eposta": "smmm.ahmetmetin@pardus.org.tr",
        "oda_sicil_no": "06/18429",
        "ebeyan_kullanici_kodu": "0618429001",
        "ebeyan_parola": "Zb9812*kL",
        "ebeyan_sifre": "TrPardus2026!",
        "sozlesme_no": "2026/00142",
        "sozlesme_tarihi": "2026-01-02",
    })

    # 1. Firma (Bilanço) e-Belgeleri
    repo.save_gib_ebelge({
        "firma_id": f1,
        "belge_no": "GIB2026000000012",
        "ettn": "550e8400-e29b-41d4-a716-446655440001",
        "belge_turu": "EARSIV",
        "yon": "GELEN",
        "tarih": "2026-01-08",
        "vkn_tckn": "4810293847",
        "unvan": "TEKNONET BİLİŞİM VE ELEKTRONİK LTD. ŞTİ.",
        "vergi_dairesi": "ÇANKAYA",
        "matrah": 18500.0,
        "kdv_orani": 20.0,
        "kdv_tutari": 3700.0,
        "toplam_tutar": 22200.0,
        "durum": "KAYDEDILDI",
        "stok_kodu": "TM-001",
    })
    repo.save_gib_ebelge({
        "firma_id": f1,
        "belge_no": "GIB2026000000018",
        "ettn": "550e8400-e29b-41d4-a716-446655440002",
        "belge_turu": "EARSIV",
        "yon": "GIDEN",
        "tarih": "2026-01-15",
        "vkn_tckn": "9812039485",
        "unvan": "YILDIZLAR LOJİSTİK VE DAĞITIM A.Ş.",
        "vergi_dairesi": "HİTİT",
        "matrah": 45000.0,
        "kdv_orani": 20.0,
        "kdv_tutari": 9000.0,
        "toplam_tutar": 54000.0,
        "durum": "KAYDEDILDI",
        "stok_kodu": "TM-002",
    })
    repo.save_gib_ebelge({
        "firma_id": f1,
        "belge_no": "GIB2026000000099",
        "ettn": "550e8400-e29b-41d4-a716-446655440009",
        "belge_turu": "EARSIV",
        "yon": "GELEN",
        "tarih": "2026-01-20",
        "vkn_tckn": "1111111111",
        "unvan": "HATALI VERİ SAĞLAYICI A.Ş.",
        "vergi_dairesi": "KAVAKLIDERE",
        "matrah": 12000.0,
        "kdv_orani": 20.0,
        "kdv_tutari": 2400.0,
        "toplam_tutar": 14400.0,
        "durum": "HATA",
        "hata_mesaji": "GİB Portal yanıt vermedi veya imza doğrulanamadı (Kod: 502)",
    })
    repo.save_gib_ebelge_rapor({
        "firma_id": f1,
        "rapor_tarihi": "2026-01-31",
        "entegrator_kodu": "GIB_PORTAL",
        "belge_sayisi": 3,
        "hata_sayisi": 1,
        "hata_mesaji": "1 adet e-Belge portal yanıt hatası nedeniyle indirilemedi.",
        "durum": "TAMAMLANDI",
    })

    # 2. Firma (İşletme Defteri) e-Belgeleri
    repo.save_gib_ebelge({
        "firma_id": f2,
        "belge_no": "GIB2026000000045",
        "ettn": "550e8400-e29b-41d4-a716-446655440010",
        "belge_turu": "EARSIV",
        "yon": "GELEN",
        "tarih": "2026-01-18",
        "vkn_tckn": "5920194821",
        "unvan": "GÜVEN KIRTASİYE SAN. VE TİC. LTD. ŞTİ.",
        "vergi_dairesi": "SEĞMENLER",
        "matrah": 14000.0,
        "kdv_orani": 10.0,
        "kdv_tutari": 1400.0,
        "toplam_tutar": 15400.0,
        "durum": "KAYDEDILDI",
    })

    # Varsayılan Zirve / Pardus Kullanıcıları (SERVER, PARDUS, DENEME)
    repo.ensure_default_kullanicilar()
