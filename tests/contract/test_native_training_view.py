"""File-only compatibility with the real v3 writer, reader and float32 ACT processors."""

from importlib.metadata import version

import pytest

from kedalion.bringup.training_view import prepare, verify_view
from kedalion.evidence.canonical import canonical_json_line

REPO_ID = "synthetic/view-contract"


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("HF_DATASETS_OFFLINE", "1")
    monkeypatch.setenv("HF_HOME", str(tmp_path / "local-cache"))
    pytest.importorskip("lerobot", reason="requires the optional locked native dataset runtime")
    assert version("lerobot") == "0.6.1"
    import numpy as np
    from lerobot.datasets import LeRobotDataset

    from kedalion.evidence.sidecar_bus import MOTOR_NAMES

    names = [f"{arm}_{motor}.pos" for arm in ("left", "right") for motor in MOTOR_NAMES]
    features = {
        key: {"dtype": "float32", "shape": (12,), "names": names}
        for key in ("action", "observation.state")
    }
    root = tmp_path / "original"
    ds = LeRobotDataset.create(
        REPO_ID,
        30,
        features,
        root=root,
        use_videos=False,
        image_writer_threads=0,
        image_writer_processes=0,
    )
    expected = []
    for episode, count in enumerate((3, 4)):
        for t in range(count):
            action = np.arange(12, dtype="float32") + np.float32(episode * 20 + t)
            ds.add_frame({"action": action, "observation.state": -action, "task": "synthetic"})
            if episode == 1:
                expected.append(action)
        ds.save_episode()
    ds.finalize()
    lock = canonical_json_line({"session_id": "synthetic", "locks": {}})
    (root / "meta/photometric_lock.json").write_bytes(lock)
    (tmp_path / "photometric_lock.json").write_bytes(lock)
    ledger = tmp_path / "gate1_ledger.jsonl"
    ledger.write_bytes(
        b"".join(
            canonical_json_line(
                {
                    "episode_index": i,
                    "session_id": "synthetic",
                    "verdict": verdict,
                }
            )
            for i, verdict in enumerate(("HOLD", "PASS"))
        )
    )
    return root, ledger, np.array(expected)


def test_native_selection_preserves_ids_and_both_normalization_means(source, tmp_path):
    import numpy as np
    from lerobot.configs.types import FeatureType, PolicyFeature
    from lerobot.datasets import LeRobotDataset
    from lerobot.policies.act.configuration_act import ACTConfig
    from lerobot.policies.factory import make_pre_post_processors

    root, ledger, expected = source
    dest = tmp_path / "selected"
    receipt = prepare(root, ledger, dest)
    selected = dest / "dataset"
    assert (
        verify_view(selected, ledger, dest / "receipt.json", receipt["receipt_sha256"]) == receipt
    )
    ds = LeRobotDataset(
        REPO_ID, root=selected, episodes=receipt["selected_episode_ids"], video_backend="pyav"
    )
    assert [int(ds[i]["index"]) for i in range(len(ds))] == [3, 4, 5, 6]
    cfg = ACTConfig(
        device="cpu",
        input_features={"observation.state": PolicyFeature(FeatureType.STATE, (12,))},
        output_features={"action": PolicyFeature(FeatureType.ACTION, (12,))},
    )
    pre, post = make_pre_post_processors(policy_cfg=cfg, dataset_stats=ds.meta.stats)
    actual = expected.mean(axis=0)
    for pipeline, key, oracle in ((pre, "observation.state", -actual), (post, "action", actual)):
        state = next(
            step.state_dict() for step in pipeline.steps if f"{key}.mean" in step.state_dict()
        )
        np.testing.assert_array_equal(state[f"{key}.mean"].numpy(), oracle)


@pytest.mark.parametrize("corruption", ["state_column_missing", "action_count_wrong"])
def test_native_source_with_incomplete_motion_evidence_refuses(source, tmp_path, corruption):
    import pyarrow as pa
    import pyarrow.parquet as pq

    root, ledger, _ = source
    folder = root / ("data" if corruption == "state_column_missing" else "meta/episodes")
    (path,) = folder.rglob("*.parquet")
    table = pq.read_table(path)
    if corruption == "state_column_missing":
        table = table.drop_columns(["observation.state"])
    else:
        name = "stats/action/count"
        values = table[name].to_pylist()
        assert values == [[3], [4]]
        values[-1] = [1]
        table = table.set_column(
            table.schema.get_field_index(name),
            name,
            pa.array(values, type=table.schema.field(name).type),
        )
    pq.write_table(table, path)
    with pytest.raises(ValueError):
        prepare(root, ledger, tmp_path / "refused")
    assert not (tmp_path / "refused").exists()
