"""Episode summary and the Table 9 claim sentence. Sim-only."""

from kedalion.sim.replay_gate import ReplayReport, claim_sentence, summarize


def _report(n: int, k: int, families: dict[str, int]) -> ReplayReport:
    return ReplayReport(
        n_frames=n,
        k_violating=k,
        first_violation_frame=0 if k else None,
        by_reason={},
        frames_by_family=families,
        responses={},
        min_distance_m={},
        max_abs_torque_nm={},
        mapping_status={"left": "identity-assumption"},
    )


REPORTS = [
    _report(100, 0, {}),
    _report(50, 3, {"cage": 3}),
    _report(80, 5, {"contact": 2, "cage": 2, "gravity_torque": 4}),
]


def test_summary_counts_episodes_and_frames():
    assert summarize(REPORTS) == {
        "n_episodes": 3,
        "k_episodes_violating": 2,
        "n_frames": 230,
        "m_frames_violating": 8,
        "k_episodes_contact_or_range": 1,
        "frames_below_cage_threshold": 5,
        "frames_over_gravity_torque": 4,
    }


def test_claim_sentence_uses_only_measured_fields():
    provenance = {
        "xml_sha256": "982c02c0" + "0" * 56,
        "menagerie_commit": "3abca2e302625cec9429c49806121ea2855cef81",
        "mujoco_version": "3.17.0",
        "platform": "macOS 26.5.2 arm64",
        "mapping_digest": "ab" * 32,
    }
    sentence = claim_sentence(summarize(REPORTS), provenance, {"left": "identity-assumption"})
    assert sentence == (
        f"Under kinematic model so101.xml (SHA-256 {provenance['xml_sha256']}, "
        "Menagerie 3abca2e3, MuJoCo 3.17.0, macOS 26.5.2 arm64) with per-unit joint mapping "
        "(left: identity-assumption; digest abababababab), 1 of 3 recorded episodes "
        "(230 frames) produce contacts or exceed joint ranges; 5 frames fall below an S9 "
        "cage threshold; 4 frames exceed the gravity-torque limit. Sim-only."
    )
