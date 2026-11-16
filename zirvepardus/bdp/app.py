"""GİB Beyanname Düzenleme Programı (BDP) Uygulama Başlatıcısı."""

from __future__ import annotations

import sys
from PyQt5 import QtCore, QtWidgets

from zirvepardus.bdp.main_window import BdpMainWindow
from zirvepardus.db.repository import Repository


def main(args: list[str] | None = None) -> int:
    """BDP ana giriş noktası."""
    if hasattr(QtCore.Qt, "AA_EnableHighDpiScaling"):
        QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    if hasattr(QtCore.Qt, "AA_UseHighDpiPixmaps"):
        QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)

    app = QtWidgets.QApplication.instance()
    owns_app = False
    if app is None:
        qt_args = [sys.argv[0]] if args is not None else sys.argv
        app = QtWidgets.QApplication(qt_args)
        owns_app = True

    app.setApplicationName("GİB Beyanname Düzenleme Programı (BDP)")
    app.setOrganizationName("Gelir İdaresi Başkanlığı")

    repo = Repository()
    win = BdpMainWindow(repo)
    win.show()

    if owns_app:
        return app.exec_()
    return 0


if __name__ == "__main__":
    sys.exit(main())
