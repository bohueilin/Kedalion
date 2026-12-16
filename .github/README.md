<div align="center">

# Kedalion

**A personal lab for teaching two robot arms to work together, where every result has to earn its place.**

*Model proposes. Environment verifies. Gate decides. Trace proves. Capability is not permission.*

`sim-only` · `no powered hardware run yet` · `Apache-2.0`

</div>

---

> In the myth, the blinded giant Orion lifts Kedalion, Hephaestus's young apprentice, onto his shoulders, and Kedalion guides him toward the sunrise.
> A sighted guide steering a strong body that cannot see: that is the relationship I want between a learned policy and the checks around it.

## Why I'm building this

I love the moment a robot does something you didn't hand-code: it picks up an object, passes it from one hand to the other, or recovers when something goes wrong. I'm just as interested in the question that comes right after: **how do you know it really worked?**

Robot learning makes it easy to fool yourself. A demo video, a lucky seed or a number without its denominator can all look like progress. Kedalion is my answer to that. Two SO-ARM101 leader-follower pairs are learning bimanual manipulation by imitation, in the ALOHA/ACT lineage, with UMI-style handheld capture planned for a later phase. Around them sits a discipline I care about as much as the robots:

- **Every result passes a gate.** A claim is `PROVEN`, `NOT_PROVEN`, `CONDITIONAL` or `INVALID_EVIDENCE`, never "looks good".
- **Every result carries its evidence.** Bundles are hash-chained with SHA-256, so tampering is visible, and they can be re-checked offline.
- **Every number keeps its context.** Success rates carry their k/n, their condition and their interval. Simulation results stay labeled as simulation.
- **Mistakes are published, not buried.** When a result turns out to be wrong or overstated, the correction gets its own entry.
- **Capability is not permission.** Passing a test never authorizes hardware. A person issues that, one session at a time.

## The evidence ladder

Kedalion climbs one rung at a time, and the README only names a rung after its gate has passed.

| Rung | Meaning | Status |
|---|---|---|
| 1 | Sim-only | **← here** |
| 2 | Sim with domain randomization | not yet |
| 3 | Sim validated against real data | not yet |
| 4 | Hardware-validated (lab, supervised) | not yet |

## The exhibit: findings written for people

The repository includes a small offline website that explains what the lab has found so far, including what went wrong. It needs no server and no network. Clone the repository and open [`docs/design/exhibit/index.html`](../docs/design/exhibit/index.html) in a browser. A few of its headlines, each labeled with its scope on the page:

- *Holding still beat every image policy tested* (sim-only)
- *A clean image could fail after compression* (sim-only)
- *A stopped camera was noticed a tick late* (fake devices; the correction has its own entry)
- *What moves after the camera stops?* An inspectable trace that checks its own digest in the browser and hides its values if the data doesn't match.

Every page links to its sources, and `SHA256SUMS` lists the files so the exhibit can be verified byte for byte.

## Part of a small family of labs

Kedalion borrows its evidence rules from its siblings, which share the same belief: **an experiment is only as good as what it can prove.**

- **[Hermes](https://github.com/bohueilin/Hermes)**: a simulation-only lab for pre-production decisions. It contains FleetLab (preregistered, paired, reproducible fleet experiments) and an ADAS scenario-evaluation lab.
- **[Hephaestus](https://github.com/bohueilin/Hephaestus)**: an evidence-gated `torch.compile` optimization lab with bundles you can verify offline.
- **Kedalion**: Hephaestus's apprentice, taking the same discipline from software into physical manipulation.

## What is not claimed

I'd rather under-claim than overclaim:

- No powered hardware run has produced evidence in this repository yet.
- Nothing here is a safety claim; each safeguard is only as good as the test it passed on the day.
- Bundles are tamper-evident through local SHA-256 chaining, not independently authenticated.
- Simulation numbers never enter an evaluation table; they stay labeled sim-only. Control runs at soft real-time, not hard real-time.
- The project is a personal, supervised, tabletop-only lab. Deployment permission is **NONE**, and every result is bounded to this rig and this protocol.

## Try it

```sh
uv sync
uv run pytest -m "not hardware and not mps and not slow"
uv run ruff check
uv run ruff format --check
```

- [`AGENTS.md`](../AGENTS.md) has the rules every contributor follows, human or AI.
- The approved design is [`docs/plans/2026-11-03-manipulation-lab-design.md`](../docs/plans/2026-11-03-manipulation-lab-design.md).
- Decisions are in [`docs/decisions/`](../docs/decisions/).
- The root [`README.md`](../README.md) is the canonical project statement that the exhibit build reads.

## Standing on shoulders

Kedalion builds on [LeRobot](https://github.com/huggingface/lerobot), [MuJoCo](https://github.com/google-deepmind/mujoco) and the [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie) SO-101 model, [TheRobotStudio's SO-ARM100/101](https://github.com/TheRobotStudio/SO-ARM100) arms, and the ideas of [Universal Manipulation Interface](https://umi-gripper.github.io/). See [`NOTICE`](../NOTICE) for full attribution.

<div align="center">

*Built with curiosity and a stubborn respect for evidence.*

Licensed under [Apache-2.0](../LICENSE).

</div>
