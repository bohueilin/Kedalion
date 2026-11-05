"""Model hygiene report and mass audit (appendix Table 9 "Hygiene checks"). Sim-only."""

from __future__ import annotations

import platform
from pathlib import Path
from typing import Annotated, Any

import mujoco
from pydantic import BaseModel, BeforeValidator, ConfigDict

from kedalion.sim.model import (
    TIMESTEP_S,
    TbdFloat,
    file_sha256,
    load_arm,
    load_config_section,
    tbd_to_none,
)


class MassAuditSettings(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    appendix_model_total_kg: float
    max_relative_deviation: float
    scale_measured_kg: dict[str, TbdFloat]


class ModelSettings(BaseModel):
    """The `model:` section of configs/sim/cage.yaml."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    xml: str
    menagerie_commit: str
    xml_sha256: str
    right_base_offset_m: Annotated[tuple[float, float, float] | None, BeforeValidator(tbd_to_none)]
    right_base_yaw_rad: TbdFloat
    mass_audit: MassAuditSettings

    @classmethod
    def from_yaml(cls, path: str | Path) -> ModelSettings:
        return cls.model_validate(load_config_section(path, "model"))


class MassAudit(BaseModel):
    model_config = ConfigDict(frozen=True)
    unit: str
    model_total_kg: float
    appendix_model_total_kg: float
    scale_measured_kg: float | None
    relative_deviation: float | None  # (model - scale) / scale
    rerun_gravity_numbers: bool | None  # |deviation| > max_relative_deviation (Table 9)


def mass_audit(model: mujoco.MjModel, unit: str, settings: MassAuditSettings) -> MassAudit:
    total = float(mujoco.mj_getTotalmass(model))
    scale = settings.scale_measured_kg.get(unit)
    deviation = None if scale is None else (total - scale) / scale
    return MassAudit(
        unit=unit,
        model_total_kg=total,
        appendix_model_total_kg=settings.appendix_model_total_kg,
        scale_measured_kg=scale,
        relative_deviation=deviation,
        rerun_gravity_numbers=None
        if deviation is None
        else abs(deviation) > settings.max_relative_deviation,
    )


def provenance(model: mujoco.MjModel, settings: ModelSettings) -> dict[str, Any]:
    """Fields Table 9 "Determinism and evidence" requires next to every sim output."""
    mac = platform.mac_ver()[0]
    system = f"macOS {mac}" if mac else f"{platform.system()} {platform.release()}"
    return {
        "mujoco_version": mujoco.__version__,
        "model_xml": settings.xml,
        "xml_sha256": file_sha256(settings.xml),
        "menagerie_commit": settings.menagerie_commit,
        "timestep_s": model.opt.timestep,
        "integrator": mujoco.mjtIntegrator(model.opt.integrator).name,
        "cone": mujoco.mjtCone(model.opt.cone).name,
        "disableflags": int(model.opt.disableflags),
        "enableflags": int(model.opt.enableflags),
        "platform": f"{system} {platform.machine()}",
    }


def hygiene_report(settings: ModelSettings) -> dict[str, Any]:
    """Software-checkable hygiene items for one arm; raises ModelCompileWarning on any warning.

    The kitchen-scale comparison stays None until scale_measured_kg is measured (TBD-measure).
    """
    model = load_arm(settings.xml)
    data = mujoco.MjData(model)
    mujoco.mj_forward(model, data)  # model zero pose: so101.xml has no keyframes
    units = settings.mass_audit.scale_measured_kg
    audits = [mass_audit(model, unit, settings.mass_audit) for unit in units]
    checks = {
        "xml_sha256_matches": file_sha256(settings.xml) == settings.xml_sha256,
        "zero_compile_warnings": True,  # load_arm raised otherwise
        "timestep_is_pinned": model.opt.timestep == TIMESTEP_S,
        "zero_pose_has_no_contacts": data.ncon == 0,
        "no_mass_deviation_over_limit": not any(a.rerun_gravity_numbers for a in audits),
    }
    return {
        "scope": "SIMULATION_ONLY",
        "passed": all(checks.values()),
        "checks": checks,
        "zero_pose_ncon": int(data.ncon),
        "mass_audit": [a.model_dump(mode="json") for a in audits],
        "provenance": provenance(model, settings),
    }
