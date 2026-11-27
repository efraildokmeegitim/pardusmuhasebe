"""Çoklu ERP Form Fabrikası — Aktif giriş/arayüz profiline göre tamamen ayrı form pencereleri açar."""

from __future__ import annotations

from typing import Any

from PyQt5 import QtWidgets

from zirvepardus.db.repository import Repository
from zirvepardus.ui.erp_adapter import get_active_erp_profile


def open_cari_kart_form(
    module: Any,
    mode: str = "NEW",
    cari_data: dict[str, Any] | None = None,
) -> bool:
    """Aktif ERP profiline göre Zirve, Logo Tiger 3 veya Mikro Cari Kart formunu açar."""
    profil = get_active_erp_profile(module)
    if profil == "LOGO_TIGER":
        from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoCariKartForm

        dlg = LogoCariKartForm(module.repo, module.firma_id, mode=mode, cari_data=cari_data, parent=module)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            if dlg.saved_cari_id:
                module.secili_cari_id = dlg.saved_cari_id
            module.refresh_all()
            module.veri_degisti.emit()
            return True
        return False

    if profil == "MIKRO":
        from zirvepardus.ui.erp_forms.mikro_forms import MikroCariKartForm

        dlg = MikroCariKartForm(module.repo, module.firma_id, mode=mode, cari_data=cari_data, parent=module)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            if dlg.saved_cari_id:
                module.secili_cari_id = dlg.saved_cari_id
            module.refresh_all()
            module.veri_degisti.emit()
            return True
        return False

    # KLASIK (Zirve Finansman)
    if mode == "NEW":
        module.new_cari_form()
    else:
        module._on_cari_selected()
    module._cari_dlg.set_mode(mode)
    return module._cari_dlg.exec_() == QtWidgets.QDialog.Accepted


def open_stok_kart_form(
    module: Any,
    mode: str = "NEW",
    stok_data: dict[str, Any] | None = None,
) -> bool:
    """Aktif ERP profiline göre Zirve, Logo Tiger 3 veya Mikro Stok/Malzeme Kart formunu açar."""
    profil = get_active_erp_profile(module)
    if profil == "LOGO_TIGER":
        from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoMalzemeKartForm

        dlg = LogoMalzemeKartForm(module.repo, module.firma_id, mode=mode, stok_data=stok_data, parent=module)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            if dlg.saved_stok_id:
                module.secili_stok_id = dlg.saved_stok_id
            module.refresh_all()
            module.veri_degisti.emit()
            return True
        return False

    if profil == "MIKRO":
        from zirvepardus.ui.erp_forms.mikro_forms import MikroStokKartForm

        dlg = MikroStokKartForm(module.repo, module.firma_id, mode=mode, stok_data=stok_data, parent=module)
        if dlg.exec_() == QtWidgets.QDialog.Accepted:
            if dlg.saved_stok_id:
                module.secili_stok_id = dlg.saved_stok_id
            module.refresh_all()
            module.veri_degisti.emit()
            return True
        return False

    # KLASIK (Zirve Finansman)
    if mode == "NEW":
        module.new_stok_form()
    else:
        module._on_stok_selected()
    module._stok_dlg.set_mode(mode)
    return module._stok_dlg.exec_() == QtWidgets.QDialog.Accepted


def open_kasa_fisi_form(
    repo: Repository,
    firma_id: int,
    parent: QtWidgets.QWidget,
    default_tur: str = "TAHSILAT",
    default_kasa_id: int | None = None,
) -> bool:
    """Aktif ERP profiline göre Kasa Fişi / Makbuzu formunu açar."""
    profil = get_active_erp_profile(parent)
    if profil == "LOGO_TIGER":
        from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoKasaFisiForm

        dlg = LogoKasaFisiForm(repo, firma_id, parent=parent, default_tur=default_tur, default_kasa_id=default_kasa_id)
        return dlg.exec_() == QtWidgets.QDialog.Accepted

    if profil == "MIKRO":
        from zirvepardus.ui.erp_forms.mikro_forms import MikroKasaFisiForm

        dlg = MikroKasaFisiForm(repo, firma_id, parent=parent, default_tur=default_tur, default_kasa_id=default_kasa_id)
        return dlg.exec_() == QtWidgets.QDialog.Accepted

    from zirvepardus.ui.erp_fis_dialogs import KasaFisiDialog

    dlg = KasaFisiDialog(repo, firma_id, parent=parent, default_tur=default_tur, default_kasa_id=default_kasa_id)
    return dlg.exec_() == QtWidgets.QDialog.Accepted


def open_banka_fisi_form(
    repo: Repository,
    firma_id: int,
    parent: QtWidgets.QWidget,
    default_tur: str = "GIRIS",
    default_banka_id: int | None = None,
) -> bool:
    """Aktif ERP profiline göre Banka Fişi / Dekontu formunu açar."""
    profil = get_active_erp_profile(parent)
    if profil == "LOGO_TIGER":
        from zirvepardus.ui.erp_forms.logo_tiger_forms import LogoBankaFisiForm

        dlg = LogoBankaFisiForm(repo, firma_id, parent=parent, default_tur=default_tur, default_banka_id=default_banka_id)
        return dlg.exec_() == QtWidgets.QDialog.Accepted

    if profil == "MIKRO":
        from zirvepardus.ui.erp_forms.mikro_forms import MikroBankaFisiForm

        dlg = MikroBankaFisiForm(repo, firma_id, parent=parent, default_tur=default_tur, default_banka_id=default_banka_id)
        return dlg.exec_() == QtWidgets.QDialog.Accepted

    from zirvepardus.ui.erp_fis_dialogs import BankaFisiDialog

    dlg = BankaFisiDialog(repo, firma_id, parent=parent, default_tur=default_tur, default_banka_id=default_banka_id)
    return dlg.exec_() == QtWidgets.QDialog.Accepted
