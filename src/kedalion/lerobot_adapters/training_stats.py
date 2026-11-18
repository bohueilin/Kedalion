"""Native LeRobot statistics for explicit training-view preparation."""

from importlib.metadata import PackageNotFoundError, version


def aggregate_episode_stats(episodes):
    try:
        if version("lerobot") != "0.6.1":
            raise ValueError("prepare requires LeRobot 0.6.1")
        import numpy as np
        from lerobot.datasets.compute_stats import aggregate_stats
        from lerobot.datasets.utils import serialize_dict
    except (ImportError, PackageNotFoundError) as exc:
        raise ValueError("prepare requires the locked LeRobot 0.6.1 dataset runtime") from exc
    arrays = []
    for ep in episodes:
        features = {}
        for name, stats in ep.items():
            features[name] = {}
            for field, values in stats.items():
                a = np.asarray(values)
                if a.ndim == 0 or a.dtype.kind not in "iuf" or not np.isfinite(a).all():
                    raise ValueError(f"invalid archived statistic for {name}/{field}")
                if field == "count" and (a.shape != (1,) or a[0] <= 0):
                    raise ValueError(f"invalid archived count for {name}")
                features[name][field] = a
        arrays.append(features)
    # Use the native estimator and quantiles, in the same sequential order as save_episode.
    aggregate = aggregate_stats(arrays) if len(arrays) == 1 else arrays[0]
    for following in arrays[1:]:
        aggregate = aggregate_stats([aggregate, following])
    return serialize_dict(aggregate)
