"""Pardus Muhasebe Bağımsız ERP Uygulamaları Paketi (Zirve, Logo Tiger 3, Mikro Jump/Fly)."""

from zirvepardus.apps.registry import (
    ERP_APP_REGISTRY,
    ErpAppSpec,
    get_erp_app,
    list_erp_apps,
    load_erp_launcher,
    register_erp_app,
)

__all__ = [
    "ERP_APP_REGISTRY",
    "ErpAppSpec",
    "get_erp_app",
    "list_erp_apps",
    "load_erp_launcher",
    "register_erp_app",
]
