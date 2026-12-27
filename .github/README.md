<div align="center">

# Kedalion

**A personal lab for teaching two robot arms to work together, where every result has to earn its place.**

`sim-only` · `no arm powered yet` · `Apache-2.0`

[Website](https://bohueilin.github.io/Kedalion/) · [Findings](https://bohueilin.github.io/Kedalion/findings.html) · [Corrections](https://bohueilin.github.io/Kedalion/corrections.html) · [Roadmap](https://bohueilin.github.io/Kedalion/roadmap.html)

</div>

## Can two arms learn a handover?

I want two tabletop robot arms to learn, from human demonstrations, to pass a portafilter replica from one to the other and turn it in a dock. A portafilter is the handled basket of an espresso machine.

**No arm has been powered, and no handover has been confirmed, even in simulation.** What exists so far is simulation, software and a record of what each study could and couldn't settle.

![Six drawings of the planned handover, seen from above. The donor hand carries the replica, the receiver comes in, its jaw closes on the handle, the load transfers, the donor's jaw releases, and the donor backs out.](../docs/design/figures/handover-question.svg)

*Planned handover, seen from above. The donor carries the basket. The receiver approaches, closes its jaw on the handle and takes the load. The donor releases the basket and backs away.*

| For a handover to work | Where it stands |
|---|---|
| Both hands must reach the replica at once | **8 of 16 cases passed the geometric check.** The model found 444 shared poses across those cases |
| A clear route must exist through all six moves | **Unresolved:** 80 attempts, 4 complete candidates, none confirmed |
| The grip must hold while the load passes | **Not tested with the replica.** Earlier simulations used a ball and fixed jaws |
| A policy must learn it from demonstrations | **Not started.** No human demonstrations have been admitted for training |
| It must work on real arms | **Not started** |

The plan uses two SO-ARM101 leader-follower pairs: a person guides the leader arms, and the followers copy. The recordings would train a policy with ACT, an imitation-learning method, through LeRobot.

## What I've finished

Five studies, each with one question and its limit.

**Can both hands reach the replica at once, and is there a clear route?** *Simulation, geometry only. The newest study.*<br>
8 of 16 cases passed the geometric grip check. Of 80 route attempts, 4 were complete, 3 of those were replayed and 0 were confirmed. That doesn't show that no route exists. Grip stability, force and load transfer weren't tested. [Arm reach](../docs/protocols/arm-reach-study.md)

**Could something that isn't a handover pass for one?** *Simulation.*<br>
Yes. A ball falling onto a flat surface satisfied all four software cues (grasp, handover, seating and turn) in 2 of 48 trials with ideal tracking, and in 0 of 48 with a fixed camera. There was no dock and no handle. The counts don't say how often this would happen on a real bench. [Falling ball](../docs/protocols/continuous-sphere-catch.md)

**Do policies that see camera images beat an arm that holds still?** *Simulation, generated training data.*<br>
No. All 12 tested tracked a moving target less closely than holding still, on each of the same 16 starts. With full simulated motion response, a controller given the model’s geometry averaged 3.95 mm of tracking error, compared with 19.17 mm for holding still. No grasp was tested. [Image tracking](https://bohueilin.github.io/Kedalion/findings.html)

**Does a strict image check survive video compression?** *Simulation.*<br>
No. The check reads small drawn instruction cards. It accepted 128 of 128 clean cards before AV1 compression and 0 of 128 after. Other codecs, crops and cameras need their own test. [Compressed images](../docs/protocols/codec-card-results.md)

**Does the supervisor notice a failed camera?** *Software stand-ins for the cameras and arms.*<br>
Only some failures. It caught missing frames at once in 25 of 25 cases, and a frozen picture with fresh timestamps in 0 of 25. This doesn't show how far a real arm would move before stopping. [Camera faults](../docs/protocols/feed-fault-bench.md)

The rest of the studies, along with tools and procedures waiting for hardware, are in [`docs/protocols`](../docs/protocols/).

## Why I'm building this

I love the moment a robot does something you didn't hand-code: it picks up an object, passes it from one hand to the other, or recovers when something goes wrong. I'm just as interested in the question that comes right after: **how do you know it really worked?**

Robot learning makes it easy to fool yourself. A demo video, a lucky seed or a number without its denominator can all look like progress. Kedalion is my answer to that:

- **Rules come before the run.** I committed the camera study's [rules](https://github.com/bohueilin/Kedalion/commit/3b35b65501458b2bb1cd066fe206dad567876f77) before the [code that ran it](https://github.com/bohueilin/Kedalion/commit/abf5aaa60106a89910edc10b3afe8164e7f87937).
- **A fix has to prove itself.** That run showed the camera check reacting one step late. I committed [new rules](https://github.com/bohueilin/Kedalion/commit/390bef3f271e52f93d27f6f7b7b0971b26a1f151), then [the fix](https://github.com/bohueilin/Kedalion/commit/e6a736c10e5b8ee84c0c606b85ca74b7a1db9eb4), and ran all 175 cases again. The check reacted one step earlier in all 50 affected cases. Every measured outcome matched in the other 125.
- **Checkers need checking too.** The arm-reach checker confirmed none of the three routes it replayed, but I hadn't first required it to confirm a known-good one. That weakness is mine, and it's part of why the route question stays open.
- **Mistakes are published, not buried.** The [corrections page](https://bohueilin.github.io/Kedalion/corrections.html) says what was wrong, what changed and what is still open.
- **Capability is not permission.** By design, a model only proposes, a supervisor checks its limits, and a person authorizes each session on real arms. So far this has run only on software stand-ins.

## What you can check

Not all the evidence is public. The programs, raw records and reviews behind the arm-reach study are kept outside this repository, and so are many earlier records. For those you get a digest: a fingerprint that can match a copy but can't show you the file.

Here is what you can check yourself:

- **Follow a camera failure step by step** on the [Inspect page](https://bohueilin.github.io/Kedalion/inspect.html). It checks its own data in your browser and hides the values if they don't match.
- **Check the website's files.** In `docs/design/exhibit/`, run `sha256sum --check --strict SHA256SUMS` (on a Mac, `shasum -a 256 -c SHA256SUMS`).
- **Generate a small simulated run and verify it** with the two commands in the [relative-motion benchmark](../docs/protocols/relative-motion-benchmark.md).
- **Run the software tests** with Python 3.12 and [uv](https://docs.astral.sh/uv/):

```sh
uv sync
uv run pytest -m "not hardware and not mps and not slow"
```

## What comes next

Everything on real arms is still a plan. The [roadmap](https://bohueilin.github.io/Kedalion/roadmap.html) has 44 steps, from backups, cameras and first power to demonstrations, training and evaluation. None has a recorded result. Any new study requires a registered scope and separate approval from the owner. Nothing here is a safety claim or permission to deploy.

## The name and the family

> In the myth, the blinded giant Orion lifts Kedalion, Hephaestus's young apprentice, onto his shoulders, and Kedalion guides him toward the sunrise.
> A sighted guide steering a strong body that cannot see: that is the relationship I want between a learned policy and the checks around it.

Kedalion borrows its evidence rules from two sibling labs: [Hermes](https://github.com/bohueilin/Hermes), for simulated pre-production decisions, and [Hephaestus](https://github.com/bohueilin/Hephaestus), for `torch.compile` optimization.

It builds on [LeRobot](https://github.com/huggingface/lerobot), [MuJoCo](https://github.com/google-deepmind/mujoco), the [MuJoCo Menagerie](https://github.com/google-deepmind/mujoco_menagerie) SO-101 model, [TheRobotStudio's SO-ARM100/101](https://github.com/TheRobotStudio/SO-ARM100) arms and the ideas of [Universal Manipulation Interface](https://umi-gripper.github.io/). See [`NOTICE`](../NOTICE) for full attribution.

To go deeper, read the [design](../docs/plans/2026-11-03-manipulation-lab-design.md), the [decisions](../docs/decisions/) and the [rules every contributor follows](../AGENTS.md), human or AI.

<div align="center">

*Built with curiosity and a stubborn respect for evidence.*

Licensed under [Apache-2.0](../LICENSE).

</div>
