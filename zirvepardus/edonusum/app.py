"""e-Dönüşüm ve Kamu Portalları Simülatörü uygulama başlatıcısı."""

from __future__ import annotations

import sys
from PyQt5 import QtCore, QtWidgets

from zirvepardus.db.repository import Repository
from zirvepardus.edonusum.main_window import EDonusumMainWindow


def main() -> int:
    """e-Dönüşüm simülatörü ana giriş noktası."""
    # HiDPI desteği
    if hasattr(QtCore.Qt, "AA_EnableHighDpiScaling"):
        QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    if hasattr(QtCore.Qt, "AA_UseHighDpiPixmaps"):
        QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)

    app = QtWidgets.QApplication.instance()
    owns_app = False
    if app is None:
        app = QtWidgets.QApplication(sys.argv)
        owns_app = True

    app.setApplicationName("ZirvePardus e-Dönüşüm Simülatörü")
    app.setOrganizationName("ZirvePardus")

    repo = Repository()
    win = EDonusumMainWindow(repo)
    win.show()

    if owns_app:
        return app.exec_()
    return 0


if __name__ == "__main__":
    sys.exit(main())
