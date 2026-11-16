# Pardus Finansman (Pardus GNU/Linux Eğitim ve Muhasebe Paketi)

[![Pardus GNU/Linux](https://img.shields.io/badge/OS-Pardus%20GNU%2FLinux-blue.svg)](https://www.pardus.org.tr/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-brightgreen.svg)](https://www.python.org/)
[![GUI](https://img.shields.io/badge/GUI-PyQt5-orange.svg)](https://www.riverbankcomputing.com/software/pyqt/)
[![License](https://img.shields.io/badge/License-GPLv3%2FMIT-yellow.svg)](#lisans-ve-yasal-bilgilendirme)

**Pardus Finansman**, Mesleki ve Teknik Anadolu Liseleri, üniversiteler, meslek yüksekokulları ve sürekli eğitim merkezlerinin **Muhasebe ve Finansman** laboratuvarlarını yerli ve milli işletim sistemimiz **Pardus GNU/Linux**'a taşırken; öğrencilerin Türkiye'deki mali müşavirlik (SMMM) ofislerindeki standart ticari yazılım alışkanlıklarına, klavye kısayollarına ve resmi mevzuat süreçlerine birebir hakim kalmasını sağlamak amacıyla sıfırdan (*clean-room*) geliştirilmiş açık kaynaklı masaüstü muhasebe ve e-Dönüşüm eğitim yazılımıdır.

Pardus üzerinde yerleşik gelen **Python 3 + PyQt5 + SQLite3** altyapısıyla çalışır; harici ticari veritabanı lisansı ya da sürekli internet bağlantısı gerektirmez.

---

## 🎯 Temel Hedef ve Özellikler

- **Milli İşletim Sistemi Uyumu**: Pardus 21, Pardus 23 ve Debian tabanlı tüm GNU/Linux dağıtımlarında tam yerel masaüstü entegrasyonu.
- **Zengin Ön Muhasebe & Ticari Paket**: Cari, Stok, Fatura, İrsaliye, Sipariş, Kasa, Banka, Çek/Senet, Gider Pusulası, Müstahsil Makbuzu ve Serbest Meslek Makbuzu (SMM).
- **Tekdüzen Hesap Planı & Genel Muhasebe**: TDHP standartlarında hesap planı, Mahsup, Tahsil, Tediye, Açılış ve Kapanış fişleri, Yevmiye Defteri, Defter-i Kebir (Muavin), Mizan ve 7/A Maliyet Yansıtma işlemleri.
- **İşletme Defteri (2. Sınıf Tacir)**: Defter-Beyan Sistemi uyumlu Gelir, Gider ve VUK 194 İşletme Hesabı Özeti (Dönem Kâr/Zarar hesabı).
- **Bordro & Personel**: Asgari ücret istisnası, SGK işçi/işveren payları, gelir/damga vergisi kesintileri ve otomatik muhasebe tahakkuku.
- **e-Dönüşüm & Kamu Portalları Simülasyonu**: Öğrencilerin gerçek staj ve meslek hayatında karşılaşacağı resmi kamu portallarının (GİB e-Beyanname, Dijital Vergi Dairesi, SGK İşveren Sistemi, Defter-Beyan, e-Defter ve e-Arşiv Fatura) birebir gerçekçi arayüzlerle eğitimi.
- **Kullanıcı & Güvenlik Yetkilendirmeleri**: SERVER yönetici şifresi, firma yasaklama, modül yetkileri, cari/kasa/banka kısıtlamaları.

---

## 🏛️ e-Dönüşüm ve Kamu Portalları Eğitim Simülasyonu

Uygulama içerisinde bağımsız çalışabilen ve ticari modüllerle tam entegre çalışan 6 büyük resmi kamu platformu simüle edilmiştir:

1. **🏛️ GİB e-Beyanname Portalı (`ebyn.gib.gov.tr`)**:
   - Paket yükleme, şematron denetimi, onay bekleyenler listesi.
   - Kanuni Süresinde, Düzeltme (DZT), Kanuni Süresinden Sonra (KSS), Pişmanlık (PŞN - VUK 371) onay seçenekleri.
   - 213 sayılı VUK standartlarında barkodlu, tahakkuk numaralı **Resmi Beyanname Tahakkuk Fişi** ve A4 beyanname dökümü.
2. **🔴 GİB Dijital Vergi Dairesi (`dijital.gib.gov.tr`)**:
   - Modern e-Devlet kimliği, mükellef özet gösterge paneli (KPI kartları).
   - VUK 107/A e-Tebligat kutusu (5 günlük yasal tebliğ süresi sayacı ve resmi evrak okuma).
   - GİB Sanal POS ile kredi kartı üzerinden vergi borcu ödeme ve elektronik tahsilat alındısı.
   - GİB Bilgi İşlem onaylı barkodlu ve karekodlu **Vergi Levhası** üretimi.
   - Elektronik dilekçe ve borcu yoktur talep yönetimi.
3. **🛡️ SGK İşveren Sistemi (`uyg.sgk.gov.tr/IsverenSistemi`)**:
   - 26 haneli resmi SGK İşyeri Sicil formatı.
   - 5510 S.K. 8. Md uyarınca **Sigortalı İşe Giriş Bildirgesi** (1 gün öncesi kuralı, ISCO-08 meslek kodları).
   - 5510 S.K. 9. Md uyarınca **Sigortalı İşten Ayrılış Bildirgesi** (10 gün süresi, 04, 05, 14, 29 vb. çıkış kodları).
   - %5 Hazine indirimi (05510 kanun numarası) destekli **MUHSGK Prim Tahakkuku** ve Aylık Hizmet Listesi.
4. **📘 Defter-Beyan Sistemi (`defterbeyan.gov.tr`)**:
   - İşletme ve serbest meslek erbabı için hızlı gelir/gider belge girişi (Fatura, e-SMM, Gider Pusulası, Müstahsil Makbuzu).
   - Pardus İşletme Defterinden tek tıkla DBS'ye veri aktarımı.
   - Gelir/Gider kayıtlarından tek tıkla otomatik KDV-1 ve MUHSGK beyannamesi oluşturma.
5. **📑 GİB e-Defter Portalı (`edefter.gov.tr`)**:
   - Yasal 5 adımlı e-Defter iş akışı:
     1. Yevmiye ve Kebir Defteri XML Hazırlama (Mizan ve TDHP Kontrollü)
     2. Mali Mühür / Nitelikli Elektronik Sertifika ile İmzalaması (PIN Doğrulama)
     3. Berat XML Paketleme
     4. GİB e-Defter Uygulamasına Berat Yükleme (Şematron Denetimi)
     5. GİB Onaylı Berat İndirme ve Bulut Yedekleme
6. **🧾 GİB e-Arşiv Fatura Portalı (5.000 / 30.000 TL)**:
   - Fatura düzenleme, satış faturası entegrasyonu, taslak takibi.
   - Cep telefonuna simüle edilen 6 haneli **GİB SMS Onay Kodu** ile imzalama.
   - ETTN, barkod ve karekod içeren resmi e-Arşiv Fatura A4 dökümü.

---

## ⌨️ Zirve Uyumlu Klavye Kısayolları

| Kısayol | Bulunduğu Ekran | Açıklama |
| :--- | :--- | :--- |
| `F1` / `Alt+F1` | Genel Muhasebe | Tekdüzen Hesap Planı rehberini açma ve hızlı sarı alt hesap tanımlama |
| `F2` | Tüm Modüller | Aktif fişi, faturayı, bordroyu veya defter kaydını kaydetme |
| `F3` | Tüm Modüller | Yeni fiş / yeni fatura / yeni cari-stok kartı oluşturma |
| `F4` | Genel Muhasebe | Seçili hesabın Defter-i Kebir (Muavin) dökümünü açma |
| `F5` | Tüm Modüller | Listeleri, mizanı ve mali tabloları yenileme / filtreleme |
| `F8` | Tüm Modüller | Yazdır / PDF kaydet / e-Belge görsel önizleme |
| `F9` | Ana Pencere | Firma ve Mali Dönem seçim penceresini açma |
| `Ctrl+K` | Fiş Girişi | Satırdaki tutardan KDV ayırma (Hariç) ve `191`/`391` ekleme |
| `Alt+K` | Fiş Girişi | KDV dahil tutardan iç yüzde yöntemiyle matrah ve KDV hesaplama |
| `Ctrl+B` | Fiş Girişi | Fişin açık kalan Borç/Alacak farkını seçili satıra aktararak denkleştirme |
| `Ctrl+F` | Genel Muhasebe | Kaydedilmiş muhasebe fişleri listesine hızlı geçiş |
| `Ctrl+Delete` | Fiş / Fatura | Seçili satırı veya ilgili evrak kaydını silme |
| `ESC` | Tüm Modüller | Aktif sekmeyi veya açık diyalog penceresini kapatma |

---

## 🚀 Kurulum ve Çalıştırma

### 1. Kaynak Koddan Doğrudan Çalıştırma
```bash
# Bağımlılıkları kontrol edin (Pardus / Debian)
sudo apt update
sudo apt install -y python3 python3-pyqt5 sqlite3

# Depoyu klonlayın
git clone https://github.com/efraildokmeegitim/zirvepardus.git
cd zirvepardus

# Ana muhasebe uygulamasını başlatın
python3 main.py

# Doğrudan e-Dönüşüm Portalları Simülatörünü başlatmak için:
python3 edonusum_main.py
```

### 2. Tek Komutla Pardus Masaüstü Kısayolu Oluşturma
Kullanıcı ev dizinine kısayol ve simge eklemek için:
```bash
chmod +x kur_pardus.sh
./kur_pardus.sh
```

### 3. Okul ve Kurum Laboratuvarları İçin `.deb` Paketi Üretme
Tüm sınıf veya laboratuvar bilgisayarlarına merkezi dağıtım yapmak için:
```bash
chmod +x paketle_deb.sh
./paketle_deb.sh

# Oluşturulan paketi kurmak için:
sudo apt install ./dist/zirvepardus_2026.1_all.deb
```

---

## 🧪 Testler

Uygulamanın tüm modülleri, yetkilendirme katmanı ve e-Dönüşüm simülasyonları birim testlerle kapsanmıştır:
```bash
python3 -m unittest discover -s tests
```

---

## ⚖️ Lisans ve Yasal Bilgilendirme

- Bu yazılım Mesleki ve Teknik Eğitim kurumlarında eğitim, staj ve laboratuvar uygulamaları amacıyla **özgün kaynak kodlarıyla** geliştirilmiştir.
- Zirve Yazılım veya herhangi bir ticari markanın tescilli kaynak kodu, veritabanı şeması veya telifli görsel materyali kullanılmamıştır; arayüz düzeni eğitim kolaylığı ve pedagojik uyum amacıyla tasarlanmıştır.
- Açık kaynak lisansları altında eğitim camiasının ve Pardus ekosisteminin kullanımına sunulmuştur.
