"""The MuJoCo engine record kept beside, never inside, the joint-map binding (Run 7 D-R)."""

import platform

import mujoco


def test_engine_record_names_the_loaded_engine():
    from kedalion.sim.engine import engine_record, platform_label

    record = engine_record()
    assert record["mujoco_version"] == mujoco.__version__
    assert record["mj_version_string"] == mujoco.mj_versionString()
    assert record["mujoco_distributions"]
    assert len(record["mujoco_distributions"]) == 1
    assert record["mujoco_distributions"] == sorted(record["mujoco_distributions"])
    assert record["python"] == platform.python_version()
    assert record["platform"] == platform_label()


def test_provenance_platform_is_the_shared_label():
    from kedalion.sim.engine import platform_label
    from kedalion.sim.hygiene import ModelSettings, provenance
    from kedalion.sim.model import load_arm

    settings = ModelSettings.from_yaml("configs/sim/cage.yaml")
    assert provenance(load_arm(settings.xml), settings)["platform"] == platform_label()
