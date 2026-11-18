"""Descriptive replay of original selected dense position/action rows, excluding other episodes."""

import json
from fractions import Fraction

import pytest

from kedalion.evidence.canonical import canonical_json_line, sha256_hex
from tests.unit.bringup.test_training_view import DATA, EP, native_fake, put
from tests.unit.bringup.test_training_view import inputs as inputs


def setup(inputs, monkeypatch, *, shift=0.0, off_shift=0.0, all_pass=False):
    view = native_fake(monkeypatch)
    root, ledger, out = inputs
    original = json.loads((root / DATA).read_bytes())
    # The second episode is selected: its state mean is the non-dyadic rational 1/3.
    frames = [
        *original[:2],
        *(
            {
                "index": i + 2,
                "episode_index": 1,
                "frame_index": i,
                "action": [a],
                "observation.state": [s],
            }
            for i, (a, s) in enumerate([(2.0, 1.0), (3.0, 0.0), (4.0, 0.0)])
        ),
    ]
    put(root, DATA, canonical_json_line(frames))
    meta = json.loads((root / EP).read_bytes())
    meta[0]["stats/action/mean"] = [2.0 + off_shift]
    meta[1].update(length=3, dataset_to_index=5)
    for key in ("action", "observation.state", "observation.images.wrist"):
        meta[1][f"stats/{key}/count"] = [3]
    meta[1]["stats/action/mean"] = [3.0 + shift]
    meta[1]["stats/observation.state/mean"] = [float(Fraction(1, 3))]
    put(root, EP, canonical_json_line(meta))
    info = json.loads((root / "meta/info.json").read_bytes())
    info["total_frames"] = 5
    info["features"]["action"]["names"] = ["left_synthetic.pos"]
    put(root, "meta/info.json", canonical_json_line(info))
    if all_pass:
        with ledger.open("ab") as handle:
            handle.write(
                canonical_json_line({"episode_index": 0, "session_id": "s-one", "verdict": "PASS"})
            )
    result = view.prepare(root, ledger, out)
    return {
        "dataset_root": out / "dataset" if result["mode"] == "PRIVATE_COPY" else root,
        "ledger": ledger,
        "receipt": out / "receipt.json",
        "receipt_sha256": result["receipt_sha256"],
    }


def seam(path, pin, columns, float_columns, *, original_frames):
    from kedalion.bringup import training_view as v

    raw = v._read(path)
    if sha256_hex(raw) != pin:
        raise ValueError("fixture shard differs from pin")
    return {c: "float32" if original_frames else "float64" for c in float_columns}, v._parquet_rows(
        path, columns
    )


def analyze(args):
    from kedalion.bringup.motion_mean_replay import replay

    return replay(**args, reader=seam)


def test_nominal_action_and_rounding_sensitive_state_means_use_exact_selected_denominators(
    inputs, monkeypatch
):
    args = setup(inputs, monkeypatch)
    r = analyze(args)
    assert r["selected_episode_ids"] == [1]
    assert r["frame_count"] == 3 and r["coordinate_comparisons"] == 2
    (ep,) = r["episodes"]
    assert ep["episode_index"] == 1 and ep["original_frame_interval"] == [2, 5]
    (c,) = ep["features"]["action"]["coordinates"]
    assert c == {
        "coordinate": 0,
        "name": "left_synthetic.pos",
        "archived_mean": 3.0,
        "recomputed_mean": 3.0,
        "archived_minus_recomputed": 0.0,
    }
    (s,) = ep["features"]["observation.state"]["coordinates"]
    assert s["name"] is None
    assert s["recomputed_mean"] == 1 / 3
    assert s["archived_minus_recomputed"] == float(Fraction.from_float(1 / 3) - Fraction(1, 3))
    assert s["archived_minus_recomputed"] != 0.0
    assert ep["features"]["observation.state"]["archived_scalar_dtype"] == "float64"
    assert r["training_view"]["receipt_sha256"] == args["receipt_sha256"]
    assert r["ledger_sha256"] == sha256_hex(args["ledger"].read_bytes())
    assert "verdict" not in r


def test_correct_count_but_shifted_selected_mean_reports_signed_error_without_a_gate(
    inputs, monkeypatch, capsys
):
    args = setup(inputs, monkeypatch, shift=2.75, off_shift=-100.0)
    r = analyze(args)
    f = r["episodes"][0]["features"]["action"]
    assert f["n_frames"] == 3
    assert f["coordinates"][0]["archived_minus_recomputed"] == 2.75
    assert r["max_abs_discrepancy"] == 2.75
    from kedalion.bringup import motion_mean_replay as m

    monkeypatch.setattr(m, "replay", lambda **kw: r)
    flags = [s for k, v in args.items() for s in ("--" + k.replace("_", "-"), str(v))]
    assert m.main(flags) == 0
    assert json.loads(capsys.readouterr().out) == r


def test_other_episodes_never_contribute_to_a_selected_numerator(inputs, monkeypatch):
    r = analyze(setup(inputs, monkeypatch, off_shift=10000))
    assert [e["episode_index"] for e in r["episodes"]] == [1]
    assert (
        r["episodes"][0]["features"]["action"]["coordinates"][0]["archived_minus_recomputed"] == 0
    )


def test_multiple_selected_episodes_in_the_same_shard_keep_original_indices_and_counts(
    inputs, monkeypatch
):
    r = analyze(setup(inputs, monkeypatch, off_shift=7, all_pass=True))
    assert [(e["episode_index"], e["features"]["action"]["n_frames"]) for e in r["episodes"]] == [
        (0, 2),
        (1, 3),
    ]
    assert [
        e["features"]["action"]["coordinates"][0]["archived_minus_recomputed"]
        for e in r["episodes"]
    ] == [7.0, 0.0]
    assert r["frame_count"] == 5


@pytest.mark.parametrize(
    "damage",
    [
        "wrong_pin",
        "foreign_ledger",
        "wrong_root",
        "replaced_shard",
        "v1",
        "redirect",
        "unrepresentable_word",
    ],
)
def test_refuses_changed_or_historical_view_and_bad_float32_word(inputs, monkeypatch, damage):
    args = setup(inputs, monkeypatch)
    if damage == "wrong_pin":
        args["receipt_sha256"] = "0" * 64
    elif damage == "foreign_ledger":
        args["ledger"].write_bytes(args["ledger"].read_bytes() + b"\n")
    elif damage == "wrong_root":
        args["dataset_root"] = inputs[0]
    elif damage == "replaced_shard":
        (args["dataset_root"] / DATA).write_bytes(b"changed")
    elif damage == "v1":
        doc = json.loads(args["receipt"].read_bytes())
        doc["schema_id"] = "kedalion.selected-training-view.v1"
        doc.pop("dense_validation")
        args["receipt"].write_bytes(canonical_json_line(doc))
        args["receipt_sha256"] = sha256_hex(args["receipt"].read_bytes())
    elif damage == "redirect":
        path = args["dataset_root"] / DATA
        path.unlink()
        path.symlink_to(inputs[0] / DATA)
    else:
        from kedalion.bringup import motion_mean_replay as m

        with pytest.raises(ValueError, match="float32"):
            m.replay(
                **args,
                reader=lambda p, h, cs, fc, **kw: (
                    seam(p, h, cs, fc, **kw)[0],
                    (
                        row | {"action": [1 / 3]} if kw["original_frames"] else row
                        for row in seam(p, h, cs, fc, **kw)[1]
                    ),
                ),
            )
        return
    with pytest.raises((OSError, ValueError)):
        analyze(args)


def test_selection_cannot_change_while_a_report_is_being_read(inputs, monkeypatch):
    args = setup(inputs, monkeypatch)
    from kedalion.bringup.motion_mean_replay import replay

    def changed(path, pin, columns, float_columns, *, original_frames):
        if original_frames:
            with args["ledger"].open("ab") as stream:
                stream.write(
                    canonical_json_line(
                        {"episode_index": 1, "verdict": "HOLD", "session_id": "s-one"}
                    )
                )
        return seam(path, pin, columns, float_columns, original_frames=original_frames)

    with pytest.raises(ValueError, match="(ledger|session)"):
        replay(**args, reader=changed)
