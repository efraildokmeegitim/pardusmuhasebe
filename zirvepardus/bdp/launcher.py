"""GİB Beyanname Düzenleme Programı (BDP) Entegrasyon ve Başlatıcı Modülü.

Bu modül:
1. Gelir İdaresi Başkanlığı'nın (GİB) resmi Java tabanlı BDP programını (ebyn / bdp.jar) tespit eder ve başlatır.
2. Zirve Pardus muhasebe verilerinden üretilen XML'leri doğrudan ebyn/beyannameler dizinine yazar.
3. ebyn/paketler dizinindeki .bxml paketlerini e-Beyanname portalı simülatörüne bağlar.
4. Java veya resmi BDP bulunamadığında ya da eğitim simülasyonu istendiğinde yerel PyQt5 simülatörüne kesintisiz geçiş sağlar.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

logger = logging.getLogger(__name__)

_BDP_CATALOG_FILE = "gecerliBeyannameler.xml"
_BDP_RUNTIME_DIR = Path("/opt/ebyn")


def _has_bdp_catalog(directory: Path) -> bool:
    return (directory / _BDP_CATALOG_FILE).is_file()


def find_ebyn_dir() -> Path | None:
    """Orijinal GİB BDP (ebyn) kök dizinini tespit eder."""
    candidates = [
        # 1. Ortam değişkeni
        Path(os.environ["GIB_BDP_DIR"]) if os.environ.get("GIB_BDP_DIR") else None,
        # 2. Proje içi yerel ebyn dizini
        Path(__file__).resolve().parents[2] / "ebyn",
        # 3. Paket kurulumu (/opt/zirvepardus/ebyn veya /opt/ebyn)
        Path("/opt/zirvepardus/ebyn"),
        Path("/opt/ebyn"),
        # 4. Kullanıcı ev dizini (~/.ebyn)
        Path.home() / ".ebyn",
    ]

    for p in candidates:
        if p and p.is_dir() and (p / "beydef.jar").is_file() and _has_bdp_catalog(p):
            return p
    return None


def find_official_bdp() -> Path | None:
    """Orijinal GİB BDP başlatıcı betiğini tespit eder."""
    # 1. Ortam değişkeni doğrudan betiği gösterebilir
    env_path = os.environ.get("GIB_BDP_PATH")
    if env_path and os.path.isfile(env_path) and os.access(env_path, os.X_OK):
        script_path = Path(env_path).resolve()
        if _has_bdp_catalog(script_path.parent):
            return script_path
        logger.warning(
            "GIB_BDP_PATH dizininde %s bulunamadı; tam BDP kurulumu aranıyor.",
            _BDP_CATALOG_FILE,
        )

    # 2. ebyn kök dizinindeki bdp.sh
    ebyn_dir = find_ebyn_dir()
    if ebyn_dir:
        bdp_sh = ebyn_dir / "bdp.sh"
        if bdp_sh.is_file():
            # Çalıştırma iznini garantiye al
            try:
                os.chmod(bdp_sh, 0o755)
            except Exception:
                pass
            return bdp_sh

    # 3. Sistem genelindeki pardus-ebyn çalıştırıcısı
    which_ebyn = shutil.which("pardus-ebyn")
    if which_ebyn:
        script_path = Path(which_ebyn).resolve()
        if _has_bdp_catalog(script_path.parent):
            return script_path
        logger.warning(
            "pardus-ebyn dizininde %s bulunamadı; başlatıcı kullanılmayacak.",
            _BDP_CATALOG_FILE,
        )

    return None


def check_official_bdp() -> tuple[bool, list[str]]:
    """Resmî BDP başlatma gereksinimlerini programı açmadan denetler."""
    catalog = _BDP_RUNTIME_DIR / _BDP_CATALOG_FILE
    script = find_official_bdp()
    diagnostics = [
        (
            f"OK: Beyanname kataloğu bulundu: {catalog}"
            if catalog.is_file()
            else (
                f"EKSİK: {catalog}\n"
                "GİB BDP veri paketini /opt/ebyn konumuna kurun "
                "(ör. sudo apt install ./ebyn_1.261104_amd64.deb)."
            )
        ),
        (
            f"OK: Resmî BDP başlatıcısı bulundu: {script}"
            if script
            else "EKSİK: Çalıştırılabilir resmî BDP başlatıcısı bulunamadı."
        ),
    ]
    return catalog.is_file() and script is not None, diagnostics


def get_ebyn_paths() -> dict[str, Path]:
    """ebyn, beyannameler ve paketler dizin yollarını döndürür ve oluşturur."""
    ebyn_dir = find_ebyn_dir()
    if not ebyn_dir:
        # Fallback dizini
        ebyn_dir = Path.home() / ".ebyn"

    beyannameler_dir = ebyn_dir / "beyannameler"
    paketler_dir = ebyn_dir / "paketler"

    try:
        beyannameler_dir.mkdir(parents=True, exist_ok=True)
        paketler_dir.mkdir(parents=True, exist_ok=True)
    except Exception as exc:
        logger.warning("ebyn alt dizinleri oluşturulurken hata: %s", exc)

    return {
        "base": ebyn_dir,
        "beyannameler": beyannameler_dir,
        "paketler": paketler_dir,
    }


def export_xml_to_ebyn(xml_content: str, dosya_adi: str) -> Path | None:
    """Verilen beyanname XML içeriğini doğrudan ebyn/beyannameler dizinine yazar."""
    try:
        paths = get_ebyn_paths()
        target = paths["beyannameler"] / dosya_adi
        target.write_text(xml_content, encoding="utf-8")
        return target
    except Exception as exc:
        logger.warning("XML ebyn/beyannameler dizinine yazılamadı: %s", exc)
        return None


def launch_official_bdp(extra_args: list[str] | None = None) -> subprocess.Popen[Any] | None:
    """Orijinal Gelir İdaresi Başkanlığı BDP Java uygulamasını başlatır."""
    if not (_BDP_RUNTIME_DIR / _BDP_CATALOG_FILE).is_file():
        logger.error(
            "Resmi BDP beyannameleri listeleyemiyor: %s eksik. "
            "GİB BDP veri paketi /opt/ebyn konumuna kurulmalıdır.",
            _BDP_RUNTIME_DIR / _BDP_CATALOG_FILE,
        )
        return None

    bdp_script = find_official_bdp()
    if not bdp_script:
        logger.error("Resmi GİB BDP başlatıcı betiği bulunamadı.")
        return None

    ebyn_dir = bdp_script.parent
    paths = get_ebyn_paths()

    env = os.environ.copy()
    # Java ayarları
    if (ebyn_dir / "java-8-openjdk-amd64").exists():
        env["JAVA_HOME"] = str(ebyn_dir / "java-8-openjdk-amd64")
        env["PATH"] = f"{env['JAVA_HOME']}/bin:{env.get('PATH', '')}"

    cmd = [str(bdp_script)]
    if extra_args:
        cmd.extend(extra_args)

    logger.info("Resmi GİB BDP başlatılıyor: %s (cwd=%s)", cmd, ebyn_dir)
    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(ebyn_dir),
            env=env,
        )
        return proc
    except Exception as exc:
        logger.error("Resmi GİB BDP başlatılamadı: %s", exc)
        return None


def launch_bdp(
    prefer_official: bool = True,
    force_simulator: bool = False,
    firma_id: int | None = None,
    repo: Any = None,
    parent: Any = None,
    args: list[str] | None = None,
    allow_simulator_fallback: bool = True,
) -> int:
    """BDP uygulamasını başlatır.

    prefer_official=True ise öncelikle sistemdeki/projedeki resmi Java GİB BDP programı
    çalıştırılır. Başarısız olursa ve allow_simulator_fallback=True ise PyQt5 BDP
    simülatörü açılır. force_simulator=True olduğunda simülatör doğrudan açılır.
    """
    args = args or []
    if "--sim" in args or "--simulator" in args:
        force_simulator = True

    if prefer_official and not force_simulator:
        official_script = find_official_bdp()
        if official_script:
            proc = launch_official_bdp()
            if proc:
                if parent is not None:
                    try:
                        from PyQt5 import QtWidgets
                        if QtWidgets.QApplication.platformName() != "offscreen":
                            QtWidgets.QMessageBox.information(
                                parent,
                                "GİB BDP Başlatıldı",
                                "Gelir İdaresi Başkanlığı'nın orijinal Beyanname Düzenleme Programı (BDP) "
                                "başarıyla başlatıldı.\n\n"
                                f"Çalışma Dizini: {official_script.parent}\n"
                                "Beyannameleriniz 'beyannameler', oluşturulan paketler 'paketler' "
                                "klasöründe yer alacaktır.",
                            )
                    except Exception:
                        pass
                return 0

        if not allow_simulator_fallback:
            logger.error(
                "Resmi BDP başlatılamadı. Python simülatörünü açmak için --sim kullanın."
            )
            return 1

    # Simülatör fallback veya açık simülatör tercihi
    from zirvepardus.bdp.app import main as sim_main
    return sim_main(args)
