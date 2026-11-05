import json
import shutil
from pathlib import Path

import pytest

from kedalion.bringup.evidence import record_measurement, seal_measurement
from kedalion.bringup.freeze import (
    FREEZE_LOG,
    FreezeRefused,
    bound_record,
    freeze,
    next_version,
    set_value,
)
from kedalion.evidence.canonical import sha256_hex
from kedalion.safety.limiter import LimitsConfig

REPO = Path(__file__).resolve().parents[3]
LIMITS = "configs/safety/limits.yaml"


@pytest.fixture
def root(tmp_path):
    for rel in ("tools/verify_bundle.py", LIMITS):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, tmp_path / rel)
    return tmp_path


def measured(root, criterion, value, threshold="TBD-measure", comparator="record"):
    """A sealed synthetic measurement and its exit record in root/exit/."""
    evidence = root / "archive" / criterion
    seal_measurement(evidence, {"measurement.json": {"value": value}})
    label = "TBD-measure synthetic test record" if threshold == "TBD-measure" else "experience test"
    record, _ = record_measurement(
        root,
        evidence,
        criterion=criterion,
        threshold=threshold,
        comparator=comparator,
        unit="deg",
        label=label,
        measured_value=value,
        run_id="test-1",
    )
    return evidence, record


def test_set_value_keeps_the_citation_and_walks_nested_keys():
    text = (REPO / LIMITS).read_text(encoding="utf-8")
    keys = ("park", "rest_pose", "follower_left", "gripper")
    out = set_value(text, keys, 12.5, "block1-11-rest-pose 0123456789ab")
    assert [line for line in out.splitlines() if "gripper: 12.5" in line] == [
        "      gripper: 12.5  # Table 8b; read at the rest fixture in Block 1"
        " | block1-11-rest-pose 0123456789ab"
    ]
    assert out.count("TBD-measure") == text.count("TBD-measure") - 1
    with pytest.raises(FreezeRefused, match="0 matching lines"):
        set_value(text, ("park", "no_such_key"), 1)
    with pytest.raises(FreezeRefused, match="holds a block"):
        set_value(text, ("park", "rest_pose"), 1)
    assert next_version("limits-v0.1.0") == "limits-v0.2.0"
    with pytest.raises(FreezeRefused, match="not <name>-v"):
        next_version("1")


def test_bound_record_refuses_missing_failed_or_changed_evidence(root):
    evidence, record = measured(root, "block1-11-rest-pose", 1.0)
    assert bound_record(root, "block1-11-rest-pose", evidence) == record
    with pytest.raises(FreezeRefused, match="no exit record"):
        bound_record(root, "block1-10-hold-load", evidence)
    other, _ = measured(root, "block1-10-hold-load", 2.0)
    with pytest.raises(FreezeRefused, match="not the evidence the record binds"):
        bound_record(root, "block1-11-rest-pose", other)
    failed, _ = measured(root, "block1-12-synthetic-limit", 1.0, threshold=0.5, comparator="<=")
    with pytest.raises(FreezeRefused, match="outcome FAIL"):
        bound_record(root, "block1-12-synthetic-limit", failed)
    (evidence / "measurement.json").write_text("{}\n", encoding="utf-8")
    with pytest.raises(FreezeRefused, match="does not verify"):
        bound_record(root, "block1-11-rest-pose", evidence)


def test_freeze_writes_bumps_logs_and_restores_a_value_the_loader_refuses(root):
    _, record = measured(root, "block1-11-rest-pose", 1.0)
    records = {"block1-11-rest-pose": record}
    before = (root / LIMITS).read_bytes()
    entry = freeze(
        root,
        LIMITS,
        "config_version",
        {("park", "still_max_step_arm_deg"): 0.2},
        records,
        check=LimitsConfig.from_yaml,
        frozen_by="R. Roe",
    )
    cfg = LimitsConfig.from_yaml(root / LIMITS)
    assert (cfg.park.still_max_step_arm_deg, cfg.config_version) == (0.2, "limits-v0.2.0")
    assert entry["version"] == ["limits-v0.1.0", "limits-v0.2.0"]
    assert entry["sha256"] == [sha256_hex(before), sha256_hex((root / LIMITS).read_bytes())]
    assert entry["records"] == {"block1-11-rest-pose": record.sha256sums_digest}
    log = root / FREEZE_LOG
    assert [json.loads(line) for line in log.read_text().splitlines()] == [entry]
    frozen = (root / LIMITS).read_bytes()
    with pytest.raises(FreezeRefused, match="does not load after the edit"):
        freeze(
            root,
            LIMITS,
            "config_version",
            {("park", "still_max_step_arm_deg"): -1.0},
            records,
            check=LimitsConfig.from_yaml,
            frozen_by="R. Roe",
        )
    assert (root / LIMITS).read_bytes() == frozen
    _, failed = measured(root, "block1-12-synthetic-limit", 1.0, threshold=0.5, comparator="<=")
    for bad in ({}, {"block1-12-synthetic-limit": failed}):  # no evidence, failed evidence
        with pytest.raises(FreezeRefused, match="a freeze binds accepted exit records"):
            freeze(
                root,
                LIMITS,
                "config_version",
                {("park", "still_max_step_arm_deg"): 0.3},
                bad,
                check=LimitsConfig.from_yaml,
                frozen_by="R. Roe",
            )
    assert (root / LIMITS).read_bytes() == frozen
    assert len(log.read_text().splitlines()) == 1
