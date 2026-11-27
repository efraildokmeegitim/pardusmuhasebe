"""Genişletilebilir ERP Uygulama Kayıt Sistemi (Plugin / Eklenti Mimarisi).

İleride ETA, Luca, Nebim, Netsis, Dia gibi yeni muhasebe / ERP uygulamalarının
eklenebilmesi için merkezi ErpAppSpec kayıt defteri sağlar.
"""

from __future__ import annotations

from dataclasses import dataclass
import importlib
from typing import Callable


@dataclass(frozen=True)
class ErpAppSpec:
    """Bağımsız bir muhasebe / ERP uygulamasının tanımı."""

    key: str
    name: str
    short_name: str
    version: str
    description: str
    accent_color: str
    bg_color: str
    badge_text: str
    module_path: str
    factory_fn: str
    sort_order: int = 100


ERP_APP_REGISTRY: dict[str, ErpAppSpec] = {}


def register_erp_app(spec: ErpAppSpec) -> None:
    """Yeni bir bağımsız ERP uygulamasını kayıt defterine ekler."""
    ERP_APP_REGISTRY[spec.key] = spec


def list_erp_apps() -> list[ErpAppSpec]:
    """Kayıtlı tüm ERP uygulamalarını sıralı olarak döndürür."""
    return sorted(ERP_APP_REGISTRY.values(), key=lambda s: (s.sort_order, s.name))


def get_erp_app(key: str) -> ErpAppSpec | None:
    """Anahtara göre kayıtlı ERP uygulamasını döndürür."""
    return ERP_APP_REGISTRY.get(key.strip().lower())


def load_erp_launcher(key: str) -> Callable[..., object]:
    """İlgili ERP uygulamasının launch fonksiyonunu dinamik olarak yükler."""
    spec = get_erp_app(key)
    if not spec:
        raise KeyError(f"Kayıtlı ERP uygulaması bulunamadı: {key}")
    mod = importlib.import_module(spec.module_path)
    return getattr(mod, spec.factory_fn)


def register_builtin_erp_apps() -> None:
    """Varsayılan 3 dahili muhasebe/ERP uygulamasını kaydeder."""
    register_erp_app(
        ErpAppSpec(
            key="zirve",
            name="Zirve Finansman",
            short_name="Zirve",
            version="v9.01",
            description="Zirve Finansman iş akışı, 3 kolonlu masaüstü ve İşletme/GM entegrasyonu.",
            accent_color="#1E3A8A",
            bg_color="#EFF6FF",
            badge_text="ZİRVE",
            module_path="zirvepardus.apps.zirve_app",
            factory_fn="launch_zirve_app",
            sort_order=10,
        )
    )
    register_erp_app(
        ErpAppSpec(
            key="logo",
            name="Logo Tiger 3 Enterprise",
            short_name="Logo Tiger 3",
            version="v2.91",
            description="Logo Tiger 3 Enterprise açılışı, ağaç menü, F9 browser ve Logo kart/fiş formları.",
            accent_color="#E65100",
            bg_color="#FFF3E0",
            badge_text="LOGO",
            module_path="zirvepardus.apps.logo_tiger_app",
            factory_fn="launch_logo_tiger_app",
            sort_order=20,
        )
    )
    register_erp_app(
        ErpAppSpec(
            key="mikro",
            name="Mikro Jump / Fly",
            short_name="Mikro v17",
            version="v17.04",
            description="6 haneli Mikro menü kodları, evrak seri/sıra takibi ve kompakt tanıtım kartları.",
            accent_color="#00838F",
            bg_color="#E0F2F1",
            badge_text="MİKRO",
            module_path="zirvepardus.apps.mikro_app",
            factory_fn="launch_mikro_app",
            sort_order=30,
        )
    )


register_builtin_erp_apps()
