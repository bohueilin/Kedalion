"""Run the scorer manual's annotation example and argv against a local archive fixture."""

import json
import re
import shlex
from pathlib import Path

from kedalion.sim import replay_index
from tests.sim.test_replay_study_inputs import Fixture


def test_manual_indexes_its_example_and_verifies_with_the_scoring_arguments(
    repo_root, tmp_path, residual_draft
):
    manual = (repo_root / "docs/protocols/replay-scorer.md").read_text()
    snippets = [json.loads(s) for s in re.findall(r"```json\n(.*?)\n```", manual, re.S)]
    annotations = next(
        s for s in snippets if s.get("schema_id") == "kedalion.replay-annotations.v1"
    )
    archive = Fixture(tmp_path, residual_draft, "TELEOP_RECORD")
    receipt = tmp_path / "frozen.json"
    receipt.write_bytes(archive.receipt.read_bytes())
    (tmp_path / "annotations.json").write_text(json.dumps(annotations))

    commands = {}
    for line in manual.replace("\\\n", " ").splitlines():
        tokens = shlex.split(line) if line.startswith("uv run ") else []
        if "-m" not in tokens:
            continue
        module = tokens[tokens.index("-m") + 1]
        args = tokens[tokens.index("-m") + 2 :]
        if module == "kedalion.sim.replay_index":
            commands["index"] = args
        elif module == "kedalion.sim.replay_residual":
            commands[args[0]] = args[1:]

    values = {
        "$STUDY": str(tmp_path),
        "$SESSIONS": str(archive.directory),
        "$PREREG_SHA256": archive.digest,
    }

    def expand(text):
        for variable, value in values.items():
            text = text.replace(variable, value)
        return text

    assert replay_index.main([expand(arg) for arg in commands["index"]]) == 0
    assert commands["score"] == commands["verify"]
    score = dict(zip(commands["score"][::2], commands["score"][1::2], strict=True))
    assert set(score) == {
        "--receipt",
        "--sha256",
        "--inputs",
        "--inputs-sha256",
        "--sessions-dir",
        "--setup-root",
        "--max-substeps",
        "--report",
    }
    assert score["--sha256"] == "$PREREG_SHA256"
    assert score["--inputs-sha256"] == "$INPUTS_SHA256"
    assert Path(expand(score["--inputs"])).is_file()
