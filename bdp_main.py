#!/usr/bin/env python3
"""GİB Beyanname Düzenleme Programı (BDP) başlatıcısı."""

import argparse

from zirvepardus.bdp.launcher import check_official_bdp, launch_bdp


def main(argv: list[str] | None = None) -> int:
    """Resmî BDP'yi veya açıkça istenen yerel simülatörü başlatır."""
    parser = argparse.ArgumentParser(
        description="GİB Beyanname Düzenleme Programı (BDP)",
        epilog="Varsayılan olarak yalnızca resmî Java BDP açılır; --check yalnızca kurulum koşullarını denetler.",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--sim",
        "--simulator",
        dest="simulator",
        action="store_true",
        help="Resmî Java BDP yerine yerel Python simülatörünü aç",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="Resmî BDP kurulumunu denetle ve çık",
    )
    options = parser.parse_args(argv)
    if options.check:
        ready, diagnostics = check_official_bdp()
        print("\n".join(diagnostics))
        return 0 if ready else 1

    return launch_bdp(
        prefer_official=True,
        force_simulator=options.simulator,
        allow_simulator_fallback=False,
    )


if __name__ == "__main__":
    raise SystemExit(main())
