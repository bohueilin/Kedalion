from pathlib import Path

from kedalion.bringup.config import Block1Config

REPO = Path(__file__).resolve().parents[3]


def test_block1_config_loads_with_cited_values():
    cfg = Block1Config.from_yaml(REPO / "configs/bringup/block1.yaml")
    assert (cfg.stage_a.n_id, cfg.stage_a.stage_c_entry_k) == (30, 21)
    assert cfg.cage_acceptance.max_residual_mm == 15.0
    assert cfg.shadow.horizons == (0, 10, 30)
