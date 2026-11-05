"""Read-only EEPROM evidence before captures that precede lab commissioning."""

import json
from dataclasses import asdict
from pathlib import Path

from kedalion.bringup.commissioning import verify
from kedalion.evidence.canonical import sha256_hex
from kedalion.hardware.bus import MotorBus
from kedalion.safety.config import load_yaml
from kedalion.safety.registers import RegisterManifest, load_write_policy


def capture_eeprom_diff(bus: MotorBus, config: Path, arm: str) -> dict:
    """Print and retain the installed follower EEPROM values; mismatches do not gate capture.

    A transport error propagates. This diagnostic writes no register, including when the
    planned value is TBD-measure; final READY verification retains its refusal semantics.
    """
    config = Path(config)
    manifest = RegisterManifest.from_yaml(config, "follower")
    eeprom = load_write_policy(config).eeprom_registers
    expected = {
        motor: {register: value for register, value in values.items() if register in eeprom}
        for motor, values in manifest.expected.items()
    }
    readback, mismatches = verify(bus, RegisterManifest(role="follower", expected=expected))
    report = {
        "role": "follower",
        "config_version": load_yaml(config)["config_version"],
        "registers_sha256": sha256_hex(config.read_bytes()),
        "expected": expected,
        "readback": readback,
        "mismatches": [asdict(mismatch) for mismatch in mismatches],
    }
    print(json.dumps({"arm": arm, "eeprom_mismatches": report["mismatches"]}, sort_keys=True))
    return report
