"""The ACT policy inside the policy process (kedalion.bringup.policy_link): one chunk per call.

act_chunks() runs in the policy process only (factory "kedalion.lerobot_adapters.act_policy:
act_chunks"). It loads the checkpoint (ACTPolicy.from_pretrained, lerobot policies/act/
modeling_act.py:42; make_pre_post_processors, policies/factory.py:150) with both processors on
the policy's device, as lerobot's policy server does (async_inference/policy_server.py:155-164),
refuses temporal ensembling (appendix Table 4a lab value None; Table 5: the remote path needs
ensembling off; lerobot rejects it unless n_action_steps is 1, policies/act/configuration_act.py:
138-142), runs one warm-up forward on zeros of the configured input shapes (the first MPS call
is slow; Table 4c item 5 times warm calls only), and returns act(frame) -> the first
n_action_steps actions of predict_action_chunk, the ones select_action would queue
(modeling_act.py:115-123), as {action name: value}; with whole_chunk=True (the SHADOW predictor)
all chunk_size actions, because appendix Table 8c compares the chunk with the human up to
h = 30 ticks. `frame` is a dataset observation frame the supervisor built (build_dataset_frame);
prepare_observation_for_inference adds the batch dimension, the task and the robot type
(policies/utils.py:97), as lerobot's sync engine does (rollout/inference/sync.py:110-116).
act.info holds the SHA-256 of model.safetensors (the digest the spec, the launch plan and the
promotion bundle bind) and the policy's n_action_steps.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from kedalion.bringup.shadow import checkpoint_sha256
from kedalion.lerobot_adapters.act_checkpoint import load_act_checkpoint


def feature_mapper(config, names):
    """The actual output mapper and declared inputs of the in-memory ACT policy."""
    state = config.input_features.get("observation.state")
    return {
        "action_names": list(names),
        "state_shape": list(state.shape) if state else None,
        "cameras_chw": [
            {"key": k, "shape": list(v.shape)} for k, v in config.image_features.items()
        ],
    }


def act_chunks(
    policy_path: str,
    task: str,
    robot_type: str,
    action_names: Sequence[str],
    device: str = "mps",
    whole_chunk: bool = False,
):
    import torch
    from lerobot.policies import prepare_observation_for_inference
    from lerobot.policies.factory import make_pre_post_processors

    policy = load_act_checkpoint(policy_path, device).to(device)
    policy.eval()
    if policy.config.temporal_ensemble_coeff is not None:
        raise ValueError("temporal ensembling is on; the policy process needs it off (Table 5)")
    on_device = {"device_processor": {"device": device}}  # as policy_server.py:155-164 does
    pre, post = make_pre_post_processors(
        policy.config,
        pretrained_path=policy_path,
        preprocessor_overrides=on_device,
        postprocessor_overrides=on_device,
    )
    n_action_steps, names = policy.config.n_action_steps, list(action_names)
    # The rollout plays the first n_action_steps (the ones select_action queues); SHADOW asks for
    # the whole chunk_size, because Table 8c compares the chunk with the human up to h = 30 ticks.
    steps = policy.config.chunk_size if whole_chunk else n_action_steps

    def chunk(batch: dict) -> list[dict[str, float]]:
        with torch.inference_mode():
            actions = post(policy.predict_action_chunk(pre(batch))[:, :steps])
        if device == "mps":
            torch.mps.synchronize()
        rows = actions.squeeze(0).cpu().numpy()
        return [dict(zip(names, map(float, row), strict=True)) for row in rows]

    shapes = {key: feature.shape for key, feature in policy.config.input_features.items()}
    chunk({key: torch.zeros((1, *shape), device=device) for key, shape in shapes.items()})

    def act(frame: dict) -> list[dict[str, float]]:
        batch = prepare_observation_for_inference(
            dict(frame), torch.device(device), task, robot_type
        )
        return chunk(batch)

    act.info = {
        "checkpoint_sha256": checkpoint_sha256(Path(policy_path)),
        "parameter_devices": sorted({str(p.device) for p in policy.parameters()}),
        "n_action_steps": n_action_steps,
        "runtime_features": feature_mapper(policy.config, names),
    }
    return act
