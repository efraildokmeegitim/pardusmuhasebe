"""Pardus Muhasebe ERP Paket Başlatıcısı (Dinamik Kayıt Defteri Tabanlı).

Kullanıcıya kayıtlı tüm ERP uygulamalarını (Zirve Finansman, Logo Tiger 3 Enterprise,
Mikro Jump/Fly ve ileride eklenecek yeni ERP'ler) şık kartlar halinde sunar.
Seçilen uygulamanın tamamen kendi giriş ekranı ve bağımsız penceresi başlatılır.
"""

from __future__ import annotations

import sys
from PyQt5 import QtCore, QtWidgets

from zirvepardus.apps.registry import ErpAppSpec, list_erp_apps, load_erp_launcher
from zirvepardus.db.repository import Repository


class ErpSuiteLauncherDialog(QtWidgets.QDialog):
    """Kayıtlı ERP uygulamalarından birini seçip başlatan kurumsal paket başlatıcı."""

    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.secilen_app_key: str | None = None
        self.setWindowTitle("Pardus Muhasebe — ERP Uygulama Seçim Merkezi")
        self.setMinimumSize(880, 480)
        self.resize(880, 480)
        self.setStyleSheet(
            "QDialog { background-color: #F1F5F9; font-family: 'DejaVu Sans', sans-serif; }"
        )

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Üst Kurumsal Başlık
        hdr = QtWidgets.QFrame()
        hdr.setStyleSheet(
            "QFrame { background-color: #0F2942; border-bottom: 3px solid #2563EB; } "
            "QLabel { background: transparent; border: none; color: #FFFFFF; }"
        )
        hl = QtWidgets.QVBoxLayout(hdr)
        hl.setContentsMargins(24, 18, 24, 18)
        hl.setSpacing(4)
        lbl_t = QtWidgets.QLabel("Pardus Muhasebe & Ticari ERP Eğitim / İşletme Paketi")
        lbl_t.setStyleSheet("font-size: 18px; font-weight: bold; color: #FFFFFF;")
        lbl_s = QtWidgets.QLabel(
            "Lütfen açmak istediğiniz bağımsız ERP uygulamasını seçiniz. "
            "Tüm uygulamalar ortak TDHP & GİB veritabanını paylaşır, ancak görünümleri birbirinden tamamen bağımsızdır."
        )
        lbl_s.setWordWrap(True)
        lbl_s.setStyleSheet("font-size: 11px; color: #CBD5E1;")
        hl.addWidget(lbl_t)
        hl.addWidget(lbl_s)
        root.addWidget(hdr)

        # Dinamik ERP Uygulama Kartları
        body = QtWidgets.QWidget()
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(22, 20, 22, 18)
        bv.setSpacing(14)

        self.cards_layout = QtWidgets.QHBoxLayout()
        self.cards_layout.setSpacing(16)
        self.app_buttons: dict[str, QtWidgets.QPushButton] = {}

        for spec in list_erp_apps():
            card = self._build_app_card(spec)
            self.cards_layout.addWidget(card)

        bv.addLayout(self.cards_layout, 1)

        bot = QtWidgets.QHBoxLayout()
        lbl_info = QtWidgets.QLabel("🔌 Yeni ERP uygulamaları zirvepardus/apps/registry.py üzerinden otomatik eklenir.")
        lbl_info.setStyleSheet("font-size: 10.5px; color: #64748B;")
        bot.addWidget(lbl_info)
        bot.addStretch(1)
        btn_close = QtWidgets.QPushButton("Kapat [Esc]")
        btn_close.setStyleSheet(
            "QPushButton { background: #FFFFFF; color: #334155; border: 1px solid #94A3B8; "
            "border-radius: 4px; padding: 7px 18px; font-weight: bold; }"
        )
        btn_close.clicked.connect(self.reject)
        bot.addWidget(btn_close)
        bv.addLayout(bot)
        root.addWidget(body, 1)

    def _build_app_card(self, spec: ErpAppSpec) -> QtWidgets.QFrame:
        card = QtWidgets.QFrame()
        card.setStyleSheet(
            f"QFrame {{ background: #FFFFFF; border: 1px solid #CBD5E1; "
            f"border-top: 5px solid {spec.accent_color}; border-radius: 6px; }}"
            "QLabel { background: transparent; border: none; }"
        )
        vl = QtWidgets.QVBoxLayout(card)
        vl.setContentsMargins(16, 16, 16, 16)
        vl.setSpacing(10)

        top = QtWidgets.QHBoxLayout()
        badge = QtWidgets.QLabel(spec.badge_text)
        badge.setStyleSheet(
            f"background: {spec.accent_color}; color: #FFFFFF; font-weight: bold; "
            "font-size: 11px; padding: 4px 10px; border-radius: 4px;"
        )
        ver = QtWidgets.QLabel(spec.version)
        ver.setStyleSheet("font-size: 11px; font-weight: bold; color: #64748B;")
        top.addWidget(badge)
        top.addStretch(1)
        top.addWidget(ver)
        vl.addLayout(top)

        lbl_name = QtWidgets.QLabel(spec.name)
        lbl_name.setWordWrap(True)
        lbl_name.setStyleSheet("font-size: 15px; font-weight: bold; color: #0F172A;")
        vl.addWidget(lbl_name)

        lbl_desc = QtWidgets.QLabel(spec.description)
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet("font-size: 11px; color: #475569;")
        vl.addWidget(lbl_desc, 1)

        btn = QtWidgets.QPushButton(f"{spec.short_name} Başlat →")
        btn.setCursor(QtCore.Qt.PointingHandCursor)
        btn.setStyleSheet(
            f"QPushButton {{ background: {spec.accent_color}; color: #FFFFFF; font-weight: bold; "
            "padding: 9px 14px; border-radius: 4px; font-size: 12px; }"
            "QPushButton:hover { opacity: 0.92; }"
        )
        btn.clicked.connect(lambda _c=False, k=spec.key: self._select_app(k))
        self.app_buttons[spec.key] = btn
        vl.addWidget(btn)
        return card

    def _select_app(self, key: str) -> None:
        self.secilen_app_key = key
        self.accept()


def launch_selected_app(
    app_key: str,
    repo: Repository,
    firma_id: int | None = None,
    kullanici_adi: str = "SERVER",
    quick: bool = False,
) -> QtWidgets.QMainWindow | None:
    """Seçilen bağımsız ERP uygulamasını dinamik olarak başlatır."""
    launcher = load_erp_launcher(app_key)
    return launcher(repo, firma_id=firma_id, kullanici_adi=kullanici_adi, quick=quick)  # type: ignore[return-value]


def main() -> int:
    from zirvepardus.config import get_db_path
    from zirvepardus.db.seed import ensure_seed_data
    from zirvepardus.theme import APP_STYLESHEET

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)

    repo = Repository(get_db_path())
    ensure_seed_data(repo)

    dlg = ErpSuiteLauncherDialog()
    if dlg.exec_() != QtWidgets.QDialog.Accepted or not dlg.secilen_app_key:
        repo.close()
        return 0

    win = launch_selected_app(dlg.secilen_app_key, repo)
    if win is None:
        repo.close()
        return 0
    win.show()
    rc = app.exec_()
    repo.close()
    return int(rc)


if __name__ == "__main__":
    raise SystemExit(main())
