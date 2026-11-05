# Provenance: Hephaestus `archived_v1_bundle`

- Source: https://github.com/bohueilin/Hephaestus at commit
  `73b31110c00bd5f8325dc0f000b2734507401920`, path `tests/data/archived_v1_bundle/`
  (last changed upstream in `0555684797c8f1071c75251e1cccc981e61e6a3c`, 2026-08-30).
- The same files are git tree `1c4f99d7255971033ac60bd0b725962795b31721`, which the public
  `main` holds from its first commit `e36f137fd39be1eedfed122f8ade2d2b6f814949` (2026-09-04)
  on; commit `73b3111` itself is not on the public `main`.
- Copied with `git archive` of that tree from a read-only checkout; Hephaestus was not
  modified.
  Upstream marks `tests/data/**` as `-text -diff`, so no line-ending conversion applies.
- Purpose: shape-compatibility fixture for `tools/verify_bundle.py --format hephaestus`
  (design 3.9). Kedalion does not re-derive the upstream verdict
  (`INVALID_EVIDENCE / methodology.noise_floor`, Hephaestus README.md lines 15 and 39);
  that needs the Hephaestus gate, which Kedalion never imports.
- License: Hephaestus carries no license file at this commit. This copy rests on the
  owner being the author of both repositories; ADR-0003 records the owner's statement
  before the repository becomes public (D-03).
- Never edit these files. `tests/contract/test_hephaestus_fixture.py` pins the
  manifest digest, and the verifier pins every other file through the manifest.
- Paths inside `dynamo_report.json` were tokenized upstream (`<PYTHON_ENV>`,
  `<TORCH_PACKAGE>`, `<HEPHAESTUS_PACKAGE>`, `<PROJECT_ROOT>`).

| File | Bytes | SHA-256 |
|---|---:|---|
| accuracy.json | 231 | 07138650e595b9669b397243aa25f5ff05b0deddb21ebe8d884f6871ad89ee19 |
| config.json | 473 | f0946b9c24f20eee32535e9dad507e9aa88fddb91da41aabce9d438b6dee6496 |
| dynamo_report.json | 141705 | 380d6500592c500c648d7b3e3648165b00505b55d82dce184842eba313ac2511 |
| env.json | 318 | f7dffe6e153a7eb7a5e85d30e96e5f9bff5de6c7e2ac29426ebf48ad62b27e87 |
| gate_criteria.yaml | 393 | e1566b35b5727cd2dcb8507800f45ee5bcb2c0ed7a96a511224d9b1bc962bd56 |
| input_plan.json | 238 | 383cf3c29474168af9b13f394cf26246e67459192e2e9f89d16f620f7809dd52 |
| manifest.json | 957 | b04f7026eaa57656e2db5e586c73cb1b54efcb34bec7a726c8016fb37c5a6811 |
| methodology.json | 789 | 6efe25d838e3f7f0373c453b62fa19b023e46aa4daeb70c750c2a3afe71b4ab2 |
| run_provenance.json | 378 | bd2f06b04359dedfaaf778233ef551a85fdd8788f90ab619142772a2ea689525 |
| timings.json | 49526 | ec8157c20ac412295016c8b2b24cc9f52e2d779110eaf7ac9ca89e18f5d3174d |
| verdict.json | 136 | 296beb85764ff279b588bfa89ffe10497c0f63e32945854330322f715e8d65b2 |
| workload.digest | 188 | 2b3aac1c5d7fff7fb96ef402c414a64d8533f322de9ddad22e7eabba01000bb1 |
