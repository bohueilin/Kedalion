"""Optional native ML authoring kept inside the LeRobot adapter boundary."""


def write_cpu_feed_fixture(dest, *, seed, action_names, cameras):
    """Save the declared small untrained ACT checkpoint and its local processors."""
    import torch
    from lerobot.configs.types import FeatureType, NormalizationMode, PolicyFeature
    from lerobot.policies.act import ACTConfig, ACTPolicy
    from lerobot.policies.factory import make_pre_post_processors

    torch.manual_seed(seed)
    torch.set_num_threads(1)
    inputs = {"observation.state": PolicyFeature(FeatureType.STATE, (12,))}
    inputs.update(
        {"observation.images." + k: PolicyFeature(FeatureType.VISUAL, (3, 8, 8)) for k in cameras}
    )
    cfg = ACTConfig(
        device="cpu",
        push_to_hub=False,
        pretrained_backbone_weights=None,
        chunk_size=50,
        n_action_steps=25,
        input_features=inputs,
        output_features={"action": PolicyFeature(FeatureType.ACTION, (12,))},
        dim_model=32,
        n_heads=4,
        dim_feedforward=64,
        n_encoder_layers=1,
        n_decoder_layers=1,
        use_vae=False,
        dropout=0.0,
        normalization_mapping={
            "STATE": NormalizationMode.IDENTITY,
            "VISUAL": NormalizationMode.IDENTITY,
            "ACTION": NormalizationMode.MEAN_STD,
        },
    )
    # An explicit reference pose and unit scales define fixture output units. No training data.
    stats = {
        "action": {
            "mean": torch.tensor([10.0 if "gripper" in k else 0.0 for k in action_names]),
            "std": torch.ones(len(action_names)),
        }
    }
    ACTPolicy(cfg).save_pretrained(dest)
    pre, post = make_pre_post_processors(cfg, dataset_stats=stats)
    pre.save_pretrained(dest)
    post.save_pretrained(dest)
