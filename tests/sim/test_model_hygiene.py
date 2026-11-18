"""Mass audit and hygiene report (appendix Table 9 "Hygiene checks"). Sim-only."""

import pytest

from kedalion.sim.hygiene import ModelSettings, hygiene_report, mass_audit
from kedalion.sim.model import load_arm

# Computed on the vendored model: 0.632006 kg of <inertial> masses + camera_mount 0.013444 kg
# (mesh 0.012 + wrist_camera_pcb box 0.001444 at default density). Table 9 states 0.644 kg.
MODEL_TOTAL_KG = 0.64545


def test_tbd_measure_values_load_as_none(cage_yaml):
    settings = ModelSettings.from_yaml(cage_yaml)
    assert settings.right_base_offset_m is None
    assert settings.right_base_yaw_rad is None
    assert settings.mass_audit.scale_measured_kg == {"left": None, "right": None}


def test_mass_audit_reports_the_model_and_waits_for_the_scale(so101_xml, cage_yaml):
    settings = ModelSettings.from_yaml(cage_yaml).mass_audit
    audit = mass_audit(load_arm(so101_xml), "left", settings)
    assert audit.model_total_kg == pytest.approx(MODEL_TOTAL_KG, abs=1e-6)
    assert audit.appendix_model_total_kg == settings.appendix_model_total_kg
    assert audit.scale_measured_kg is None
    assert audit.rerun_gravity_numbers is None


def test_mass_audit_flags_a_deviation_over_the_table9_limit(so101_xml, cage_yaml):
    base = ModelSettings.from_yaml(cage_yaml).mass_audit
    limit = base.max_relative_deviation
    model = load_arm(so101_xml)
    near = base.model_copy(update={"scale_measured_kg": {"left": MODEL_TOTAL_KG / (1 + limit / 2)}})
    far = base.model_copy(update={"scale_measured_kg": {"left": MODEL_TOTAL_KG / (1 + 2 * limit)}})
    assert mass_audit(model, "left", near).rerun_gravity_numbers is False
    assert mass_audit(model, "left", far).rerun_gravity_numbers is True
    assert mass_audit(model, "left", far).relative_deviation == pytest.approx(2 * limit)


def test_hygiene_report_passes_on_the_vendored_model(cage_yaml, repo_root, monkeypatch):
    monkeypatch.chdir(repo_root)  # model.xml in the config is repo-relative
    report = hygiene_report(ModelSettings.from_yaml(cage_yaml))
    assert report["passed"] is True, report["checks"]
    from kedalion.sim.engine import engine_record

    assert report["checks"]["nativeccd_enabled"] is True
    assert report["provenance"]["engine"] == engine_record()
    assert "mjDSBL_NATIVECCD" not in report["provenance"]["disableflags_names"]
    assert report["scope"] == "SIMULATION_ONLY"
    assert report["zero_pose_ncon"] == 0
    assert report["provenance"]["mujoco_version"] == "3.17.0"
    assert report["provenance"]["integrator"] == "mjINT_IMPLICITFAST"
    assert [a["unit"] for a in report["mass_audit"]] == ["left", "right"]


def test_hygiene_names_set_flags_and_detects_disabled_nativeccd(cage_yaml, monkeypatch):
    import mujoco

    from kedalion.sim import hygiene

    settings = ModelSettings.from_yaml(cage_yaml)
    model = load_arm(settings.xml)
    disabled = int(mujoco.mjtDisableBit.mjDSBL_NATIVECCD) | int(mujoco.mjtDisableBit.mjDSBL_CONTACT)
    model.opt.disableflags = disabled
    model.opt.enableflags = int(mujoco.mjtEnableBit.mjENBL_ENERGY)
    monkeypatch.setattr(hygiene, "load_arm", lambda xml: model)
    report = hygiene_report(settings)
    assert report["passed"] is False
    assert report["checks"]["nativeccd_enabled"] is False
    assert report["provenance"]["disableflags"] == disabled
    assert set(report["provenance"]["disableflags_names"]) == {"mjDSBL_CONTACT", "mjDSBL_NATIVECCD"}
    assert report["provenance"]["enableflags_names"] == ["mjENBL_ENERGY"]


def test_hygiene_discloses_an_engine_without_nativeccd_option(cage_yaml, monkeypatch):
    from types import SimpleNamespace

    from kedalion.sim import hygiene

    # The pinned engine has this flag. A different API cannot answer this hygiene check.
    monkeypatch.setattr(hygiene.mujoco, "mjtDisableBit", SimpleNamespace(__members__={}))
    with pytest.raises(ValueError, match="engine.*mjDSBL_NATIVECCD"):
        hygiene_report(ModelSettings.from_yaml(cage_yaml))
