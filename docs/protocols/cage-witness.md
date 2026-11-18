# Step 25 landmark witness report (F-02)

Use this offline comparison to review fresh step-25 observations alongside the model landmarks used to inspect a joint map. It answers “where did the model place this point, and where did an independently referenced observer place the corresponding physical point?” The existing step-25 `fk_check` and its gripperframe criterion remain the acceptance procedure. This report computes no clearance margin, decision or motion authority.

## What the 23 points mean

Each arm uses its own pinned `so101.xml` and frozen unit calibration. All predictions and residuals use the local `baseframe` site axes and origin. The two arms' coordinates cannot be subtracted to obtain a bench-space distance.

| Landmarks per pose | Definition in the pinned model | Correspondence needed from an observer |
| --- | --- | --- |
| One `gripperframe` | Site origin at `(0.012, −0.000218, −0.098127)` m in the gripper body frame. The jaw hinge is on its child body. | The step-25 CSV supplies the owner's location of the site in the arm-base frame. An external-frame witness may also specify this point. |
| Six `fixed_jaw_sph_tip1..3` and `moving_jaw_sph_tip1..3` | Centers of the six 0.00075 m radius collision spheres. The moving jaw follows the captured gripper percentage and its calibrated endpoints. | A mesh vertex, the nearest surface point or a visually convenient fingertip can differ from the sphere center. Describe how the measurement locates that particular center. |
| Sixteen `camera_box1_corner0..7` and `camera_box2_corner0..7` | The box centers plus the rotated signed half-extents, respectively `(0.015, 0.015, 0.003)` and `(0.021, 0.021, 0.003)` m. Index 0 has local signs `(-,-,-)`, index 1 `(-,-,+)`, continuing in lexicographic XYZ order to index 7 `(+,+,+)`. | A housing corner or screw may occupy a different point. Describe the correspondence for the indicated box and corner. |

These definitions come from the pinned model and `sim.identification.cage_keypoints`. The runtime cage uses geometric distances over surfaces. Sampling landmark coordinates does not characterize the minimum surface clearance between samples. Physical landmarks lacking a justified correspondence stay unmeasured.

## Input packet

Keep the source files next to a study index. All references are single-component filenames and lowercase SHA-256 digests of the exact file bytes. An archive can contain one or both pose tables. The report identifies the absent arm. Give each arm the original step-25 CSV with six calibrated joint columns ending in `.pos` and `x_m,y_m,z_m` in arm-base metres. Body joint readings are degrees, jaw readings are 0–100 percent. Rows are numbered from zero after the header. Measurements from a different pose, jaw setting or follower do not describe that row.

An index has this shape. Replace angle-bracket fields with the retained values. The calibration digest is the project's canonical manifest digest for the session.

```json
{
  "schema_id": "kedalion.cage-witness-input.v1",
  "source_kind": "OWNER_OBSERVATIONS",
  "calibration_manifest_digest": "<canonical four-arm calibration digest>",
  "arms": {
    "left": {
      "poses": {"file": "poses_left.csv", "sha256": "<digest>"},
      "step25_datum_relationship": "shared_with_mapping",
      "frames": {"survey": {"file": "left-datum.json", "sha256": "<digest>"}},
      "witnesses": {"file": "left-witnesses.json", "sha256": "<digest>"}
    }
  }
}
```

Use `SYNTHETIC` for a generated packet. The source-kind label is supplied by its creator. Use `shared_with_mapping` for a pose table referenced to the same physical mark used for mapping, or `unknown` when its ancestry is uncertain. Submit independent gripperframe coordinates through the witness list so that their frame is traceable. Omit `frames` and `witnesses` for a gripperframe-only archive.

Each named frame points to a JSON datum with a 3 × 3 proper rotation, translation in metres, source relationship and derivation. The convention uses column vectors, `p_base = R @ p_survey + translation_to_base_m`. Record the survey axes, fiducials, how they realize the intended model origin, how the transform was calculated, and when it was fixed relative to observing the scored points. Supply the pre-existing registration, independent of the scored landmarks. The tool applies the supplied matrix directly. Rotation validation checks numerical orthogonality and determinant +1 only. A rigid transform can still have a physical registration error.

```json
{
  "rotation_to_base": [[1,0,0],[0,1,0],[0,0,1]],
  "translation_to_base_m": [0,0,0],
  "relationship_to_mapping_datum": "owner_declared_independent",
  "derivation": "<describe how a separate reference realized the model base axes and origin>",
  "reference_source": {"file":"datum-observations.csv","sha256":"<digest>"}
}
```

Identity and zero above illustrate the encoding. Use independently established values for the actual setup. The frame's relationship can also be `unknown` or `shared_with_mapping`. Each witness supplies a row index, exact keypoint name, named frame, measured XYZ in that frame and a nonempty description locating that physical landmark. Multiple frames may observe the same landmark. Each row/keypoint/frame triple occurs once. Example with synthetic coordinates:

```json
[
  {"row":0,"keypoint":"moving_jaw_sph_tip1","frame":"survey",
   "xyz_m":[0.1,0.2,0.3],"correspondence":"<explain how the named sphere center was located>",
   "observation_source":{"file":"survey-readings.csv","sha256":"<digest>"}}
]
```

Keep separate raw registration and landmark sources when claiming independent registration. Shared bytes between a raw source and the unit's mapping evidence are labelled `shared_mapping_source`, even if the filename changed. A common raw registration/landmark file is labelled `common_datum_and_observation_source`. Missing raw backing for an independence declaration yields `unknown`. File digests preserve bytes. They cannot establish independence between different files derived from the same physical reference.

## Run and interpret

From the candidate repository root, set `WITNESS_STUDY` to the index and `WITNESS_REPORT` to a fresh report pathname. Write stdout to a new file. Input errors are printed on stderr and return exit code 2.

```sh
( set -C; uv run --locked python -m kedalion.sim.cage_witness \
    --study "$WITNESS_STUDY" > "$WITNESS_REPORT" )
```

The software verifies the existing maps for both followers, their sealed exit artifacts, session calibration digest, engine and model asset pin. The report binds its index and sources by digest. It lists predicted XYZ for all 23 model points, each measured XYZ in both its declared frame and the model frame, and the signed difference `measured − predicted` and its Euclidean norm in millimetres. Unmeasured points have an empty observations list. Coverage shows available observations per pose and counts of covered poses per keypoint, including those with a separately backed owner-declared independent datum.

The report compares the five body readings against the archived map's fit and validation samples using the Table 1.11 encoder-step tolerance. For each posture match it records whether the numeric gripperframe XYZ is identical as well. This can expose accidental reuse. A distinct posture or unequal coordinate does not establish that the measurement method is independent.

A displaced base mark can cancel from the held-out gripperframe residual if both mapping and evaluation use that mark. The synthetic regression plants this displacement and recovers its signed components with a separate rigid registration. A real comparison also contains landmark-localization, repeatability and registration errors. No independent measurements or physical correspondences are supplied by this repository. The F-02 choice of landmarks or clearance policy remains with the owner.
