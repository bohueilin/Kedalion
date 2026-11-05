import hashlib
import logging

import numpy as np

from kedalion.lerobot_adapters.sidecar_robot import (
    BUS_LOGGER,
    arm_buses,
    frame_hash,
    retry_counter,
)


def test_frame_hash_retry_counter_and_arm_buses(fake_bimanual):
    frame = np.arange(4 * 4 * 3, dtype=np.uint8).reshape(4, 4, 3)
    assert frame_hash(frame, 2) == hashlib.sha256(frame[::2, ::2].tobytes()).hexdigest()
    assert frame_hash(frame, 2) != frame_hash(frame, 1)
    counter = retry_counter()
    assert counter is retry_counter()  # attached once per process
    before = counter.failed
    logging.getLogger(BUS_LOGGER).debug("Failed to sync read 'Present_Position' on ids=[1]")
    assert counter.failed == before + 1
    assert sorted(arm_buses(fake_bimanual)) == ["left", "right"]
