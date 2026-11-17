"""MuJoCo engine record kept beside, never inside, joint-map bindings (Run 7 D-R). Sim-only.

Core module: imports only `mujoco` and the standard library. Never calls
`importlib.metadata.version("mujoco")`: under the 4.0 `mujoco-core` distribution it raises
PackageNotFoundError (the owner's sim-only MuJoCo 4.0 review).
"""

from __future__ import annotations

import importlib.metadata
import platform

import mujoco


def platform_label() -> str:
    """Operating system, release and machine, for example `macOS 26.5.2 arm64`."""
    mac = platform.mac_ver()[0]
    system = f"macOS {mac}" if mac else f"{platform.system()} {platform.release()}"
    return f"{system} {platform.machine()}"


def engine_record() -> dict[str, object]:
    """The loaded engine; recorded for re-fitting sealed samples, compared by no consumer."""
    return {
        "mujoco_version": mujoco.__version__,
        "mj_version_string": mujoco.mj_versionString(),
        "mujoco_distributions": sorted(
            importlib.metadata.packages_distributions().get("mujoco", [])
        ),
        "python": platform.python_version(),
        "platform": platform_label(),
    }
