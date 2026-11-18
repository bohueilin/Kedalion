"""Shared LeRobot observation feature/payload construction for rollout and stub timing."""


def dataset_features(inner):
    """The rollout dataset's action/observation feature construction (LeRobot 0.6.1)."""
    from lerobot.datasets import aggregate_pipeline_dataset_features, create_initial_features
    from lerobot.processor import make_default_processors
    from lerobot.utils.feature_utils import combine_feature_dicts

    t_proc, _, o_proc = make_default_processors()
    return combine_feature_dicts(
        aggregate_pipeline_dataset_features(
            pipeline=t_proc,
            initial_features=create_initial_features(action=inner.action_features),
            use_videos=True,
        ),
        aggregate_pipeline_dataset_features(
            pipeline=o_proc,
            initial_features=create_initial_features(observation=inner.observation_features),
            use_videos=True,
        ),
    )


def observation_payload(inner):
    """The actual rollout refill payload, including camera arrays sent through the pipe."""
    return feature_payload(dataset_features(inner))


def feature_payload(features):
    """Build the actual observation and retain layout only at its first completed packing."""
    from lerobot.utils.constants import OBS_STR
    from lerobot.utils.feature_utils import build_dataset_frame

    def shape(value):
        dimensions = getattr(value, "shape", None)
        return list(dimensions) if dimensions is not None else None

    def pack(obs):
        frame = build_dataset_frame(features, obs, prefix=OBS_STR)
        if pack.first_frame is None:
            names = features.get("observation.state", {}).get("names")
            pack.first_frame = {
                "state_names": list(names) if names is not None else None,
                "state_shape": shape(frame.get("observation.state")),
                "cameras_hwc": [
                    {"key": key, "shape": shape(value)}
                    for key, value in frame.items()
                    if key.startswith("observation.images.")
                ],
            }
        return frame

    pack.first_frame = None
    return pack
