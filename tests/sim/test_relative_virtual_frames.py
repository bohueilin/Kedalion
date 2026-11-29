"""Source-addressed RGB arrays produced by model kinematics and archived pinholes."""

import json
from pathlib import Path

import mujoco
import numpy as np
import pytest

from kedalion.evidence.canonical import sha256_hex
from kedalion.sim.model import MOTORS, bimanual_model
from kedalion.sim.virtual_stereo import VirtualCamera

XML = Path("third_party/menagerie/robotstudio_so101/so101.xml")
NAMES = ("virtual_wide_minus", "virtual_wide_plus", "virtual_top")


def source_cameras():
    views = []
    for y in (-0.84, 0.44):
        c = VirtualCamera.look_at(
            [1.1, y, 0.7], [0.2, -0.2, 0.2], [0, 0, 1], [640, 480], [480, 480], [319.5, 239.5]
        )
        views.append(
            dict(
                center_m=c.center.tolist(),
                world_to_camera=c.world_to_camera.tolist(),
                size_px=list(c.size),
                focal_px=c.focal.tolist(),
                principal_px=c.principal.tolist(),
            )
        )
    return {
        "scope": "SIMULATION_ONLY_PERFECT_POINT_CORRESPONDENCES",
        "camera_pairs": {"wide": views},
        "camera_focus_m": [0.2, -0.2, 0.2],
    }


def test_virtual_names_pixel_centers_and_top_pose():
    from kedalion.lerobot_adapters.synthetic_relative_frames import virtual_views

    original = source_cameras()
    views = virtual_views(original, 10)
    assert tuple(views) == NAMES
    point = np.array([0.23, -0.19, 0.26])
    for i, (_, cam) in enumerate(list(views.items())[:2]):
        full = original["camera_pairs"]["wide"][i]
        c = VirtualCamera(
            np.asarray(full["center_m"]),
            np.asarray(full["world_to_camera"]),
            (640, 480),
            np.asarray(full["focal_px"]),
            np.asarray(full["principal_px"]),
        )
        assert cam.size == (64, 48)
        np.testing.assert_allclose(cam.project(point), (c.project(point) + 0.5) / 10 - 0.5)
    top = views[NAMES[2]]
    target = np.asarray(original["camera_focus_m"])
    assert top.center[2] > target[2]
    assert np.array_equal(top.center[:2], target[:2])
    assert np.linalg.norm(top.center - target) == pytest.approx(
        np.linalg.norm(views[NAMES[0]].center - target)
    )
    np.testing.assert_allclose(top.project(target), [31.5, 23.5])


@pytest.mark.parametrize("change", ["roundoff", "reflection", "scope", "duplicate"])
def test_malformed_camera_geometry_is_refused(change):
    from kedalion.lerobot_adapters.synthetic_relative_frames import virtual_views

    cameras = source_cameras()
    if change == "roundoff":
        cameras["camera_pairs"]["wide"][0]["size_px"][0] = 641
    if change == "reflection":
        cameras["camera_pairs"]["wide"][0]["world_to_camera"][0] = [
            -x for x in cameras["camera_pairs"]["wide"][0]["world_to_camera"][0]
        ]
    if change == "scope":
        cameras["scope"] = "OTHER"
    if change == "duplicate":
        cameras["camera_pairs"]["wide"][1] = cameras["camera_pairs"]["wide"][0]
    with pytest.raises(ValueError):
        virtual_views(cameras, 10)


def test_two_real_model_anchors_keep_distal_midpoints_and_named_pixels(tmp_path):
    from kedalion.lerobot_adapters.synthetic_relative_frames import rasterize, virtual_views

    model = bimanual_model(XML, [0, -0.4, 0])
    donor, receiver = [0.3, -0.22, 0.44], [-0.2, 0.12, 0.38]
    pairs = np.array(
        [
            [donor + receiver, [0.35, -0.21, 0.44] + receiver],
            [donor + receiver, [0.25, -0.23, 0.44] + receiver],
        ]
    )
    # Second original episode shares its twin's starting posture.
    keys = [
        ("train", 0, 0, 0, 0, -1),
        ("train", 0, 0, 1, 0, -1),
        ("train", 1, 1, 0, 0, 1),
        ("train", 1, 1, 1, 0, 1),
    ]
    # Reconstruct site error independently on a second MjData with explicit joint addresses.
    other = mujoco.MjData(model)
    errors = np.zeros((2, 2, 3))
    positions = []
    for ep, seq in enumerate(pairs):
        for t, values in enumerate(seq):
            for j, side in enumerate(("left", "right")):
                for i, motor in enumerate(MOTORS):
                    joint = model.joint(side + "_" + motor)
                    other.qpos[joint.qposadr] = values[3 * j + i] if i < 3 else np.mean(joint.range)
            mujoco.mj_forward(model, other)
            positions.append(
                [other.site(side + "_gripperframe").xpos.tolist() for side in ("left", "right")]
            )
            left, right = np.array(positions[-1])
            if not t:
                left0, right0 = left, right
            errors[ep, t] = (left - left0) - (right - right0)
    arrays = {"paired": pairs, "current_error_m": errors}
    palette = {"background": [25, 29, 32], "donor": [244, 37, 201], "receiver": [12, 233, 219]}
    views = virtual_views(source_cameras(), 10)
    rasterize(tmp_path, model, keys, arrays, views, palette, 0.012)
    rgb = np.load(tmp_path / "rgb.npy", allow_pickle=False)
    assert rgb.shape == (4, 3, 48, 64, 3) and rgb.dtype == np.uint8
    assert np.array_equal(rgb[0], rgb[2])
    assert len({rgba.tobytes() for rgba in rgb[0]}) == 3
    assert not np.array_equal(rgb[1], rgb[3])
    rows = [json.loads(line) for line in (tmp_path / "frames.jsonl").read_bytes().splitlines()]
    for i, row in enumerate(rows):
        assert row["raster_index"] == i
        assert row["source_episode"] == keys[i][2] and row["source_frame"] == keys[i][3]
        assert np.array_equal(row["gripperframes_m"], positions[i])
        assert row["rgb_sha256"] == {
            name: sha256_hex(rgb[i, k].tobytes()) for k, name in enumerate(NAMES)
        }
        assert np.array_equal(
            np.asarray(row["qpos_model_rad"]).reshape(2, 6)[:, :3].reshape(-1),
            pairs[keys[i][2], keys[i][3]],
        )
    errors[0, 1, 0] += 1e-4
    corrupt = tmp_path / "corrupt"
    corrupt.mkdir()
    with pytest.raises(ValueError, match="site displacement"):
        rasterize(corrupt, model, keys, arrays, views, palette, 0.012)


def test_source_join_rejects_reordered_episode_or_wrong_endpoint():
    from kedalion.lerobot_adapters.synthetic_relative_frames import source_keys

    a = {"group": np.array([1, 1, 96, 96]), "direction": np.array([-1, 1, -1, 1])}
    partitions = {"train": [0, 1], "held_out": [2, 3]}
    parts = {}
    for part, eps in partitions.items():
        parts[part] = {
            "frames": 2 * 3,
            "episodes": [
                {
                    "source_episode": ep,
                    "native_episode": i,
                    "group": int(a["group"][ep]),
                    "direction": int(a["direction"][ep]),
                    "source_endpoint_frame": 3,
                    "native_global_from": 3 * i,
                    "native_global_to": 3 * (i + 1),
                }
                for i, ep in enumerate(eps)
            ],
        }
    assert source_keys(parts, partitions, a, 4)[6] == ("held_out", 0, 2, 0, 96, -1)
    parts["held_out"]["episodes"].reverse()
    with pytest.raises(ValueError, match="lineage"):
        source_keys(parts, partitions, a, 4)
    parts["held_out"]["episodes"].reverse()
    parts["train"]["episodes"][0]["source_endpoint_frame"] = 4
    with pytest.raises(ValueError, match="lineage"):
        source_keys(parts, partitions, a, 4)


def test_missing_dependency_pin_refuses_before_model_compilation(tmp_path):
    from kedalion.lerobot_adapters.synthetic_relative_frames import verify_model_members

    (tmp_path / "so101.xml").write_bytes(b"test-model")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/jaw.stl").write_bytes(b"mesh")
    pins = {"so101.xml": sha256_hex(b"test-model"), "assets/jaw.stl": sha256_hex(b"mesh")}
    assert verify_model_members(tmp_path / "so101.xml", pins) is None
    with pytest.raises(ValueError, match="inventory"):
        verify_model_members(tmp_path / "so101.xml", {"so101.xml": pins["so101.xml"]})
    with pytest.raises(ValueError, match="model member"):
        verify_model_members(tmp_path / "so101.xml", pins | {"assets/jaw.stl": "a" * 64})


def test_live_observations_match_the_dataset_writer_at_the_same_poses(tmp_path):
    from kedalion.lerobot_adapters.synthetic_live_views import LiveViews
    from kedalion.lerobot_adapters.synthetic_relative_frames import rasterize, virtual_views

    model = bimanual_model(XML, [0, -0.4, 0])
    views = virtual_views(source_cameras(), 10)
    palette = {"background": [25, 29, 32], "donor": [244, 37, 201], "receiver": [12, 233, 219]}
    pose = np.array([[0.1, 0.2, 0.3, -0.2, -0.3, -0.4], [-0.2, 0.3, 0.2, 0.4, 0.3, 0.2]])
    keys = [("train", i, i, 0, 0, sign) for i, sign in enumerate((-1, 1))]
    arrays = {"paired": pose[:, None, :], "current_error_m": np.zeros((2, 1, 3))}
    rasterize(tmp_path, model, keys, arrays, views, palette, 0.012)
    reference = np.load(tmp_path / "rgb.npy")
    bench = LiveViews(model, views, palette, 0.012)
    states, images = bench.observe(pose)
    np.testing.assert_array_equal(images, reference)
    np.testing.assert_array_equal(states[:, [0, 1, 2, 6, 7, 8]], np.rad2deg(pose).astype("float32"))
    np.testing.assert_array_equal(states[:, [5, 11]], 50)
    assert states.dtype == np.float32 and images.dtype == np.uint8
    changed = pose[::-1]
    new_states, new_images = bench.observe(changed)
    np.testing.assert_array_equal(new_states, states[::-1])
    np.testing.assert_array_equal(new_images, images[::-1])
    assert not np.array_equal(new_images[0], images[0])


@pytest.mark.parametrize("case", ["order", "nonfinite", "empty", "axes", "range"])
def test_live_observation_refuses_undefined_model_inputs(case):
    from kedalion.lerobot_adapters.synthetic_live_views import LiveViews
    from kedalion.lerobot_adapters.synthetic_relative_frames import virtual_views

    model = bimanual_model(XML, [0, -0.4, 0])
    views = virtual_views(source_cameras(), 10)
    palette = {"background": [25, 29, 32], "donor": [244, 37, 201], "receiver": [12, 233, 219]}
    q = np.zeros((1, 6))
    if case == "order":
        views = dict(reversed(list(views.items())))
    if case == "empty":
        q = q[:0]
    if case == "axes":
        q = q[:, :5]
    if case == "nonfinite":
        q[0, 2] = np.nan
    if case == "range":
        q[0, 5] = 2 * np.pi
    with pytest.raises(ValueError):
        LiveViews(model, views, palette, 0.012).observe(q)
