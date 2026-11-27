"""Uygulama 1: Zirve Finansman Bağımsız Masaüstü Uygulaması."""

from __future__ import annotations

import sys
from PyQt5 import QtWidgets

from zirvepardus.db.repository import Repository


def launch_zirve_app(
    repo: Repository,
    firma_id: int | None = None,
    kullanici_adi: str = "SERVER",
    quick: bool = False,
) -> QtWidgets.QMainWindow | None:
    """Zirve Finansman uygulamasını kendi giriş diyaloğu ve ana penceresiyle başlatır."""
    from zirvepardus.ui.login_firma import FirmaSecimDialog
    from zirvepardus.ui.main_window import MainWindow

    if firma_id is None:
        firmalar = repo.list_firmalar()
        if quick and firmalar:
            firma_id = int(firmalar[0]["id"])
        else:
            dlg = FirmaSecimDialog(repo, varsayilan_profil="KLASIK")
            if dlg.exec_() != QtWidgets.QDialog.Accepted or not dlg.secilen_firma_id:
                return None
            firma_id = int(dlg.secilen_firma_id)
            kullanici_adi = dlg.txt_kullanici.text().strip() or "SERVER"

    win = MainWindow(repo, firma_id=int(firma_id), kullanici_adi=kullanici_adi, arayuz_profili="KLASIK")
    win.setWindowTitle(f"Zirve Finansman v9.01 — {win.windowTitle()}")
    return win


def main() -> int:
    from zirvepardus.config import get_db_path
    from zirvepardus.db.seed import ensure_seed_data
    from zirvepardus.theme import APP_STYLESHEET

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)

    repo = Repository(get_db_path())
    ensure_seed_data(repo)
    win = launch_zirve_app(repo)
    if win is None:
        repo.close()
        return 0
    win.show()
    rc = app.exec_()
    repo.close()
    return int(rc)


if __name__ == "__main__":
    raise SystemExit(main())
