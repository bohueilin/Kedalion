import argparse
import json
import shutil
from pathlib import Path

import pytest
import yaml

from kedalion import cli, ports_cli

HERE = Path(__file__).resolve()
REPO = HERE.parents[3]
IOREG = HERE.parents[2] / "fixtures/bringup/ioreg_sample.txt"


def run(argv):
    parser = argparse.ArgumentParser()
    ports = parser.add_subparsers(dest="command", required=True).add_parser("ports")
    ports_cli.add_subcommands(ports.add_subparsers(dest="ports_command", required=True))
    args = parser.parse_args(argv)
    return args.func(args)


@pytest.fixture
def root(tmp_path):
    (tmp_path / "tools").mkdir()
    shutil.copy(REPO / "tools/verify_bundle.py", tmp_path / "tools/verify_bundle.py")
    (tmp_path / "configs/robots").mkdir(parents=True)
    data = yaml.safe_load((REPO / "configs/robots/ports.yaml").read_text())
    data["buses"] = {
        "follower_left": {"vid": 0x1A86, "pid": 0x55D3, "serial": "5A46A00001"},
        "follower_right": {"vid": 0x1A86, "pid": 0x55D3, "serial": "5A46A00002"},
    }
    (tmp_path / "configs/robots/ports.yaml").write_text(yaml.safe_dump(data))
    return tmp_path


def test_map_writes_evidence_and_diff(root, capsys):
    first = root / "archive/usb-1"
    assert (
        run(
            [
                "ports",
                "map",
                "--evidence-dir",
                str(first),
                "--ioreg-file",
                str(IOREG),
                "--root",
                str(root),
            ]
        )
        == 0
    )
    devices = json.loads((first / "usb_map.json").read_bytes())["devices"]
    assert [d["location"] for d in devices] == ["0-1", "3-1", "3-1.2", "3-1.3"]
    data = json.loads((first / "usb_map.json").read_bytes())
    data["devices"] = [d for d in data["devices"] if d["serial"] != "5A46A00002"]
    (root / "before.json").write_text(json.dumps(data))
    capsys.readouterr()
    run(
        [
            "ports",
            "map",
            "--evidence-dir",
            str(root / "archive/usb-2"),
            "--ioreg-file",
            str(IOREG),
            "--diff",
            str(root / "before.json"),
            "--root",
            str(root),
        ]
    )
    assert capsys.readouterr().out.startswith("NEW 1a86:55d3 serial=5A46A00002 location=3-1.2")


def test_map_record_writes_week0_row(root, capsys):
    argv = [
        "ports",
        "map",
        "--evidence-dir",
        str(root / "archive/usb-3"),
        "--ioreg-file",
        str(IOREG),
        "--record",
        "--run-id",
        "week0-usb-3",
        "--root",
        str(root),
    ]
    assert run(argv) == 0
    assert capsys.readouterr().out.strip().endswith("PASS exit/week0-10-usb-map.json")


def test_kedalion_ports_offers_g5_list_and_check_and_week0_map(root):
    evidence = root / "archive/usb-4"
    argv = [
        "ports",
        "map",
        "--evidence-dir",
        str(evidence),
        "--ioreg-file",
        str(IOREG),
        "--root",
        str(root),
    ]
    assert cli.main(argv) == 0
    assert (evidence / "usb_map.json").is_file()
    parser = cli.build_parser()
    for action in ("list", "check", "map --evidence-dir e", "bind --evidence-dir e --run-id r"):
        assert parser.parse_args(["ports", *action.split()]).func is not None
