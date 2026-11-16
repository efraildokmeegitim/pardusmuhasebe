"""Uygulama yapılandırma sabitleri ve veri dizini yönetimi."""

from pathlib import Path
import os

APP_TITLE = "Pardus Muhasebe (Ticari + Genel Muhasebe + İşletme Defteri)"
APP_SHORT_NAME = "Pardus Muhasebe"
APP_VERSION = "2026.1 (Pardus Eğitim ve SMMM Sürümü)"


def get_data_dir() -> Path:
    """Kullanıcı veri dizinini döndürür (test ortamında özelleştirilebilir)."""
    env_dir = os.environ.get("ZIRVEPARDUS_DATA_DIR")
    if env_dir:
        path = Path(env_dir)
    else:
        xdg = os.environ.get("XDG_DATA_HOME")
        base = Path(xdg) if xdg else (Path.home() / ".local" / "share")
        path = base / "zirvepardus"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_db_path() -> Path:
    """Varsayılan SQLite veritabanı yolunu döndürür."""
    return get_data_dir() / "zirvepardus_data.sqlite3"


DEFTER_TURLERI = [
    ("BILANCO", "Genel Muhasebe (Bilanço Esası - 1. Sınıf)"),
    ("ISLETME", "İşletme Defteri (2. Sınıf Tacir - DBS)"),
    ("SERBEST", "Serbest Meslek Kazanç Defteri"),
]

FIS_TURLERI = [
    ("MAHSUP", "1 - Mahsup Fişi"),
    ("TAHSIL", "2 - Tahsil Fişi (100 Kasa Borç)"),
    ("TEDIYE", "3 - Tediye Fişi (100 Kasa Alacak)"),
    ("ACILIS", "4 - Açılış Fişi"),
    ("KAPANIS", "5 - Kapanış Fişi"),
]

BELGE_TURLERI = [
    ("FT", "Fatura"),
    ("EF", "e-Fatura / e-Arşiv"),
    ("PSF", "Perakende Satış Fişi"),
    ("MK", "Makbuz / Tahsilat"),
    ("DK", "Banka Dekontu"),
    ("CK", "Çek Bordrosu"),
    ("SN", "Senet Bordrosu"),
    ("BR", "Ücret Bordrosu"),
    ("SMM", "Serbest Meslek Makbuzu"),
    ("DG", "Diğer Resmi Belge"),
]

KDV_ORANLARI = [0, 1, 10, 20]

BIRIMLER = ["Adet", "Kg", "Lt", "Metre", "Paket", "Koli", "Saat", "Hizmet"]
