"""Modül içi Çoklu ERP Arayüz Adaptörü (Logo Tiger 3 Browser/F9 & Mikro Seri/Sıra).

Klasik Finansman profilinde tamamen gizli kalarak mevcut arayüzü %100 korur.
Logo Tiger 3 veya Mikro profili seçildiğinde her modülün üstüne ilgili ERP'nin
işlem şeridini, F9 bağlı işlemler menüsünü, Ins/F2/F10/Alt+S kısayollarını ve
Mikro Evrak Seri/Sıra alanlarını dinamik olarak ekler.
"""

from __future__ import annotations

from typing import Callable

from PyQt5 import QtCore, QtGui, QtWidgets

from zirvepardus.erp_profiles import (
    MODULE_PROFILE_META,
    get_module_display_title,
    normalize_profile_code,
)


class ErpModuleStrip(QtWidgets.QFrame):
    """Modül üstünde Logo Tiger 3 veya Mikro Jump/Fly aksiyon şeridi."""

    def __init__(
        self,
        module_key: str,
        parent: QtWidgets.QWidget,
        on_new: Callable[[], None] | None = None,
        on_save: Callable[[], None] | None = None,
        on_guide: Callable[[], None] | None = None,
        f9_actions: list[tuple[str, Callable[[], None]]] | None = None,
        show_evrak_seri: bool = False,
    ) -> None:
        super().__init__(parent)
        self.module_key = module_key
        self._on_new = on_new
        self._on_save = on_save
        self._on_guide = on_guide
        self._f9_actions = list(f9_actions or [])
        self._show_evrak_seri = show_evrak_seri
        self._profil = "KLASIK"
        self._shortcuts: list[QtWidgets.QShortcut] = []

        self.setObjectName("ErpModuleStrip")
        hl = QtWidgets.QHBoxLayout(self)
        hl.setContentsMargins(10, 4, 10, 4)
        hl.setSpacing(6)

        self.lbl_badge = QtWidgets.QLabel("")
        self.lbl_badge.setStyleSheet(
            "font-weight: bold; font-size: 10.5px; padding: 2px 8px; border-radius: 3px;"
        )
        hl.addWidget(self.lbl_badge)

        self.lbl_title = QtWidgets.QLabel("")
        self.lbl_title.setStyleSheet("font-weight: bold; font-size: 11px;")
        hl.addWidget(self.lbl_title)

        # Mikro Evrak Seri / Sıra Alanı
        self.evrak_box = QtWidgets.QWidget()
        el = QtWidgets.QHBoxLayout(self.evrak_box)
        el.setContentsMargins(6, 0, 6, 0)
        el.setSpacing(4)
        lbl_sr = QtWidgets.QLabel("Evrak Seri:")
        lbl_sr.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #006064;")
        self.txt_seri = QtWidgets.QLineEdit("A")
        self.txt_seri.setMaximumWidth(36)
        self.txt_seri.setAlignment(QtCore.Qt.AlignCenter)
        lbl_no = QtWidgets.QLabel("Sıra:")
        lbl_no.setStyleSheet("font-size: 10.5px; font-weight: bold; color: #006064;")
        self.txt_sira = QtWidgets.QLineEdit("000001")
        self.txt_sira.setMaximumWidth(70)
        self.txt_sira.setAlignment(QtCore.Qt.AlignRight)
        el.addWidget(lbl_sr)
        el.addWidget(self.txt_seri)
        el.addWidget(lbl_no)
        el.addWidget(self.txt_sira)
        hl.addWidget(self.evrak_box)

        hl.addStretch(1)

        # Aksiyon butonları
        self.btn_new = QtWidgets.QPushButton("Ins • Ekle")
        self.btn_new.setCursor(QtCore.Qt.PointingHandCursor)
        if self._on_new:
            self.btn_new.clicked.connect(self._on_new)
        else:
            self.btn_new.setVisible(False)
        hl.addWidget(self.btn_new)

        self.btn_save = QtWidgets.QPushButton("F2 • Kaydet")
        self.btn_save.setCursor(QtCore.Qt.PointingHandCursor)
        if self._on_save:
            self.btn_save.clicked.connect(self._on_save)
        else:
            self.btn_save.setVisible(False)
        hl.addWidget(self.btn_save)

        self.btn_f9 = QtWidgets.QPushButton("F9 • İşlemler ▾")
        self.btn_f9.setCursor(QtCore.Qt.PointingHandCursor)
        self.f9_menu = QtWidgets.QMenu(self)
        for label, cb in self._f9_actions:
            self.f9_menu.addAction(label, cb)
        self.btn_f9.setMenu(self.f9_menu)
        if not self._f9_actions:
            self.btn_f9.setVisible(False)
        hl.addWidget(self.btn_f9)

        self.btn_guide = QtWidgets.QPushButton("F10 • Rehber")
        self.btn_guide.setCursor(QtCore.Qt.PointingHandCursor)
        if self._on_guide:
            self.btn_guide.clicked.connect(self._on_guide)
        else:
            self.btn_guide.setVisible(False)
        hl.addWidget(self.btn_guide)

        self.lbl_shortcut_hint = QtWidgets.QLabel("")
        self.lbl_shortcut_hint.setStyleSheet("font-size: 10px; color: #475569;")
        hl.addWidget(self.lbl_shortcut_hint)

        self._register_shortcuts(parent)
        self.apply_profile("KLASIK")

    def _register_shortcuts(self, host: QtWidgets.QWidget) -> None:
        def _bind(seq: str, cb: Callable[[], None] | None) -> None:
            if not cb:
                return
            sc = QtWidgets.QShortcut(QtGui.QKeySequence(seq), host)
            sc.setContext(QtCore.Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda: cb() if self._profil != "KLASIK" else None)
            self._shortcuts.append(sc)

        _bind("Insert", self._on_new)
        _bind("F9", self._trigger_f9_menu)
        _bind("F10", self._on_guide)
        _bind("Alt+S", self._on_save)
        _bind("Alt+K", self._on_save)

    def _trigger_f9_menu(self) -> None:
        if self._profil == "LOGO_TIGER" and self._f9_actions and self.btn_f9.isVisible():
            pos = self.btn_f9.mapToGlobal(QtCore.QPoint(0, self.btn_f9.height()))
            self.f9_menu.exec_(pos)

    def apply_profile(self, profil_kodu: str | None) -> None:
        profil = normalize_profile_code(profil_kodu)
        self._profil = profil
        if profil == "KLASIK":
            self.setVisible(False)
            return

        self.setVisible(True)
        meta = MODULE_PROFILE_META.get(self.module_key, {})
        baslik = get_module_display_title(self.module_key, profil, self.module_key)
        hint = str((meta.get("kisayollar") or {}).get(profil, ""))

        if profil == "LOGO_TIGER":
            self.setStyleSheet(
                "QFrame#ErpModuleStrip { background: #EEF3FA; border: 1px solid #9FB6D4; border-left: 4px solid #E65100; border-radius: 3px; }"
                "QPushButton { background: #FFFFFF; color: #1B365D; border: 1px solid #9FB6D4; border-radius: 3px; padding: 3px 9px; font-weight: bold; font-size: 10.5px; }"
                "QPushButton:hover { background: #FFF3E0; border-color: #E65100; }"
            )
            self.lbl_badge.setText("LOGO TIGER 3")
            self.lbl_badge.setStyleSheet(
                "background: #1B365D; color: #FFFFFF; font-weight: bold; font-size: 10px; padding: 2px 8px; border-radius: 3px;"
            )
            self.lbl_title.setText(baslik)
            self.lbl_title.setStyleSheet("color: #1B365D; font-weight: bold; font-size: 11px;")
            self.evrak_box.setVisible(False)
            self.btn_new.setVisible(bool(self._on_new))
            self.btn_new.setText("Ins • Yeni")
            self.btn_save.setVisible(bool(self._on_save))
            self.btn_save.setText("F2 • Kaydet")
            self.btn_f9.setVisible(bool(self._f9_actions))
            self.btn_guide.setVisible(bool(self._on_guide))
            self.btn_guide.setText("F10 • Liste")
            self.lbl_shortcut_hint.setText(hint)
        elif profil == "MIKRO":
            mikro_kod = str(meta.get("mikro_kod", "000000"))
            self.setStyleSheet(
                "QFrame#ErpModuleStrip { background: #E0F2F1; border: 1px solid #80CBC4; border-left: 4px solid #00838F; border-radius: 3px; }"
                "QPushButton { background: #FFFFFF; color: #263238; border: 1px solid #80CBC4; border-radius: 3px; padding: 3px 9px; font-weight: bold; font-size: 10.5px; }"
                "QPushButton:hover { background: #B2EBF2; border-color: #00838F; }"
            )
            self.lbl_badge.setText(f"MİKRO {mikro_kod}")
            self.lbl_badge.setStyleSheet(
                "background: #263238; color: #80DEEA; font-weight: bold; font-size: 10px; padding: 2px 8px; border-radius: 3px;"
            )
            self.lbl_title.setText(baslik)
            self.lbl_title.setStyleSheet("color: #006064; font-weight: bold; font-size: 11px;")
            self.evrak_box.setVisible(self._show_evrak_seri)
            self.btn_new.setVisible(bool(self._on_new))
            self.btn_new.setText("F4 • Yeni")
            self.btn_save.setVisible(bool(self._on_save))
            self.btn_save.setText("Alt+S • Kaydet")
            self.btn_f9.setVisible(False)
            self.btn_guide.setVisible(bool(self._on_guide))
            self.btn_guide.setText("F10 • Rehber")
            self.lbl_shortcut_hint.setText(hint)


def attach_erp_strip(
    widget: QtWidgets.QWidget,
    layout: QtWidgets.QVBoxLayout,
    module_key: str,
    on_new: Callable[[], None] | None = None,
    on_save: Callable[[], None] | None = None,
    on_guide: Callable[[], None] | None = None,
    f9_actions: list[tuple[str, Callable[[], None]]] | None = None,
    show_evrak_seri: bool = False,
) -> ErpModuleStrip:
    """Modül layout'unun en üstüne ErpModuleStrip ekler ve profil güncelleme metodunu bağlar."""
    strip = ErpModuleStrip(
        module_key=module_key,
        parent=widget,
        on_new=on_new,
        on_save=on_save,
        on_guide=on_guide,
        f9_actions=f9_actions,
        show_evrak_seri=show_evrak_seri,
    )
    layout.insertWidget(0, strip)
    widget.erp_strip = strip  # type: ignore[attr-defined]
    widget.apply_erp_profile = strip.apply_profile  # type: ignore[attr-defined]
    return strip
