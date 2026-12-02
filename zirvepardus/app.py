"""ZirvePardus masaüstü uygulaması başlatıcı modülü."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys


def _ensure_runtime_dir() -> None:
    """Kısıtlı laboratuvar oturumlarında Qt runtime dizini uyarısını önler."""
    cur = os.environ.get("XDG_RUNTIME_DIR", "")
    if not cur or not os.access(cur, os.W_OK):
        fallback_rt = Path("/tmp") / f"zirvepardus-runtime-{os.getuid()}"
        fallback_rt.mkdir(mode=0o700, parents=True, exist_ok=True)
        os.environ["XDG_RUNTIME_DIR"] = str(fallback_rt)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="zirvepardus",
        description="Pardus GNU/Linux için Zirve Finansman iş akışı uyumlu Ön Muhasebe, İşletme Defteri ve Genel Muhasebe uygulaması.",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Firma seçim ekranını atlayarak ilk firmayı doğrudan açar.",
    )
    parser.add_argument(
        "--firma",
        type=str,
        default="",
        help="Belirtilen kısa kodlu firmayı doğrudan açar (Örn: 01_YILDIZ veya 02_ISLETME).",
    )
    parser.add_argument(
        "--db",
        type=str,
        default="",
        help="Özel SQLite veritabanı dosya yolu kullanır.",
    )
    parser.add_argument(
        "--app",
        type=str,
        default="",
        choices=["", "zirve", "logo", "mikro", "launcher"],
        help="Belirtilen bağımsız ERP uygulamasını veya paket başlatıcısını açar.",
    )
    return parser.parse_args(argv)


def create_app_window_for_profile(
    repo,
    firma_id: int,
    kullanici_adi: str = "PARDUS",
    profil: str = "KLASIK",
):
    """Seçilen giriş sekmesine göre ilgili ERP uygulamasının kendi bağımsız ana penceresini oluşturur."""
    from zirvepardus.erp_profiles import normalize_profile_code

    kod = normalize_profile_code(profil)
    if kod == "LOGO_TIGER":
        from zirvepardus.apps.logo_tiger_app import LogoTigerMainWindow

        return LogoTigerMainWindow(repo, firma_id=int(firma_id), kullanici_adi=kullanici_adi)
    if kod == "MIKRO":
        from zirvepardus.apps.mikro_app import MikroMainWindow

        return MikroMainWindow(repo, firma_id=int(firma_id), kullanici_adi=kullanici_adi)

    from zirvepardus.ui.main_window import MainWindow

    return MainWindow(repo, firma_id=int(firma_id), kullanici_adi=kullanici_adi, arayuz_profili="KLASIK")


def main(argv: list[str] | None = None) -> int:
    _ensure_runtime_dir()
    args = parse_args(argv)

    from PyQt5 import QtCore, QtGui, QtWidgets

    from zirvepardus.config import APP_SHORT_NAME, APP_TITLE, get_db_path
    from zirvepardus.db.repository import Repository
    from zirvepardus.db.seed import ensure_seed_data
    from zirvepardus.theme import APP_STYLESHEET, make_badge_icon
    from zirvepardus.ui.login_firma import FirmaSecimDialog
    from zirvepardus.ui.main_window import MainWindow

    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    from zirvepardus.ui.zirve_classic_theme import install_window_maximize_support
    install_window_maximize_support(app)
    app.setApplicationName(APP_SHORT_NAME)
    app.setApplicationDisplayName(APP_TITLE)
    app.setStyle("Fusion")
    app.setFont(QtGui.QFont("DejaVu Sans", 9))
    app.setStyleSheet(APP_STYLESHEET)
    app.setWindowIcon(make_badge_icon("ZP", "#16324F", "#FFFDE7", 64))

    db_path = Path(args.db).expanduser().resolve() if args.db else get_db_path()
    repo = Repository(db_path)
    ensure_seed_data(repo)

    firmalar = repo.list_firmalar()
    secilen_id: int | None = None
    kullanici = "PARDUS"
    secilen_profil = "KLASIK"

    if args.firma:
        hedef_kod = args.firma.strip().upper()
        eslesen = next((f for f in firmalar if f["kisa_kod"].upper() == hedef_kod), None)
        if eslesen:
            secilen_id = int(eslesen["id"])

    if args.app:
        from zirvepardus.apps.launcher import ErpSuiteLauncherDialog, launch_selected_app

        app_key = args.app.strip().lower()
        if app_key == "launcher":
            l_dlg = ErpSuiteLauncherDialog()
            if l_dlg.exec_() != QtWidgets.QDialog.Accepted or not l_dlg.secilen_app_key:
                repo.close()
                return 0
            app_key = l_dlg.secilen_app_key
        win_indep = launch_selected_app(
            app_key,
            repo,
            firma_id=secilen_id if (secilen_id is not None or args.quick) else None,
            kullanici_adi=kullanici,
            quick=args.quick,
        )
        if win_indep is None:
            repo.close()
            return 0
        win_indep.show()
        rc = app.exec_()
        repo.close()
        return int(rc)

    if secilen_id is None and args.quick and firmalar:
        secilen_id = int(firmalar[0]["id"])

    if secilen_id is None:
        dlg = FirmaSecimDialog(repo)
        if dlg.exec_() != QtWidgets.QDialog.Accepted or not dlg.secilen_firma_id:
            repo.close()
            return 0
        secilen_id = int(dlg.secilen_firma_id)
        kullanici = dlg.txt_kullanici.text().strip() or "PARDUS"
        secilen_profil = getattr(dlg, "secilen_profil", "KLASIK")

    win = create_app_window_for_profile(
        repo,
        firma_id=secilen_id,
        kullanici_adi=kullanici,
        profil=secilen_profil,
    )
    win.show()
    rc = app.exec_()
    repo.close()
    return int(rc)
