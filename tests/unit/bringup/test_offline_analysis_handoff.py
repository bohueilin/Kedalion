"""The normal lab manuals must lead a second analyst to shipped, offline procedures."""

import re
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parents[3] / "docs"


@pytest.mark.parametrize(
    ("document", "procedures"),
    [
        (
            "plans/CURRENT_STATE.md",
            [
                "replay-scorer",
                "task1-milestones",
                "trajectory-smoothness",
                "grader-agreement",
                "intervention-report",
                "chunk-seams",
                "block-chronology",
                "latency-components",
                "cage-witness",
                "park-path-study",
                "map-mark-sensitivity",
                "park-diagnostic",
                "row6-host-review",
                "slot-clock",
                "episode-labels",
                "selected-training-view",
                "offline-act-training",
                "stage-a-cell-coverage",
                "stage-a-training-attempt",
                "stage-a-checkpoint-lineage",
                "session-cell-progress",
                "motion-mean-replay",
                "native-training-reproducibility",
                "synthetic-imitation-study",
                "checkpoint-artifacts",
                "runtime-feature-order",
                "cohort-source-map",
                "cohort-frame-moments",
                "synthetic-optimizer-journal",
                "native-synthetic-update-recorder",
                "synthetic-relative-readback",
                "synthetic-imitation-feedback",
                "synthetic-imitation-chunks",
                "relative-motion-benchmark",
                "relative-motion-affine",
                "relative-motion-actuators",
                "native-relative-motion-imitation",
                "synthetic-marker-rasters",
                "stereo-relative-motion-control",
                "stereo-same-path",
                "trajectory-shape-transfer",
                "park-coordinate-comparison",
                "synthetic-video-readback",
                "synthetic-train-cohort",
                "synthetic-act-forward",
                "synthetic-act-heldout",
                "synthetic-expanded-heldout",
                "synthetic-forecast-groups",
                "synthetic-constant-stats",
                "synthetic-stats-comparison",
                "synthetic-camera-roles",
                "fresh-relative-motion-replication",
                "bimanual-act-chunk-playback",
                "bimanual-causal-history",
                "simulated-jaw-support",
                "bimanual-object-support",
                "paired-jaw-orientation-survey",
                "gripperframe-datum-stress",
                "docking-angle-observability",
            ],
        ),
        ("protocols/replay-residual.md", ["replay-scorer"]),
        (
            "protocols/evaluation.md",
            [
                "task1-milestones",
                "intervention-report",
                "chunk-seams",
                "latency-components",
                "grader-agreement",
                "block-chronology",
                "trajectory-smoothness",
            ],
        ),
        ("protocols/commissioning.md", ["cage-witness"]),
        ("protocols/native-training-reproducibility.md", ["synthetic-imitation-study"]),
    ],
)
def test_normal_reader_can_follow_existing_protocol_links(document, procedures):
    source = DOCS / document
    links = {
        (source.parent / dest).resolve()
        for dest in re.findall(r"\[[^\]]+\]\(([^)]+)\)", source.read_text())
    }
    expected = {DOCS / "protocols" / (procedure + ".md") for procedure in procedures}
    assert all(path.is_file() for path in expected)
    assert not expected - links, sorted(path.name for path in expected - links)
