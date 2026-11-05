import pytest

from kedalion.evidence.canonical import canonical_json_line, strict_json_loads
from kedalion.evidence.trace import (
    GENESIS_HASH,
    ChainWriter,
    TraceIntegrityError,
    verify_chain,
    write_chain,
)

# TR-1, computed: SHA-256 over the canonical record without current_hash.
TR1_HASHES = (
    "878b868ee21668d3df22a890d6266644d4c5eb4467712506ee0e2ed26545cf19",
    "9911c571e1b438560726957ff5d26ce330f2c412640a666d81a6b8c3864d0047",
)


def _records(path):
    return [strict_json_loads(line) for line in path.read_bytes().splitlines()]


def _rewrite(path, records):
    path.write_bytes(b"".join(canonical_json_line(record) for record in records))


def test_tr1_golden_chain(tmp_path):
    path = tmp_path / "events.jsonl"
    root = write_chain(path, [{"event": "start"}, {"event": "stop"}])
    records = _records(path)
    assert records[0]["previous_hash"] == GENESIS_HASH == "0" * 64
    assert tuple(record["current_hash"] for record in records) == TR1_HASHES
    assert records[1]["previous_hash"] == TR1_HASHES[0]
    assert root == TR1_HASHES[1] == verify_chain(path.read_bytes())


def test_writer_streams_and_refuses_to_overwrite(tmp_path):
    path = tmp_path / "steps.jsonl"
    with ChainWriter(path) as writer:
        first = writer.append({"tick": 0})
        assert path.read_bytes() == canonical_json_line(first)
    with pytest.raises(FileExistsError):
        ChainWriter(path)


def test_reserved_fields_are_refused(tmp_path):
    with ChainWriter(tmp_path / "events.jsonl") as writer, pytest.raises(ValueError):
        writer.append({"sequence": 7})


def _tamper_payload(records):
    records[1]["event"] = "edited"
    return records


def _drop_first(records):
    return records[1:]


def _drop_middle(records):
    return [records[0], records[2]]


def _swap(records):
    return [records[1], records[0], records[2]]


def _relink(records):
    records[1]["previous_hash"] = "f" * 64
    return records


@pytest.mark.parametrize(
    ("mutate", "message"),
    [
        (_tamper_payload, "current hash mismatch at sequence 1"),
        (_drop_first, "expected sequence 0, observed 1"),
        (_drop_middle, "expected sequence 1, observed 2"),
        (_swap, "expected sequence 0, observed 1"),
        (_relink, "previous hash mismatch at sequence 1"),
    ],
)
def test_tampering_is_named(tmp_path, mutate, message):
    path = tmp_path / "events.jsonl"
    write_chain(path, [{"event": "a"}, {"event": "b"}, {"event": "c"}])
    _rewrite(path, mutate(_records(path)))
    with pytest.raises(TraceIntegrityError, match=message):
        verify_chain(path.read_bytes())


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", "trace contains no events"),
        (b'{"sequence":0}', "trace must end with a newline"),
        (b"not json\n", "line 0 is not strict JSON"),
        (b'{ "sequence": 0 }\n', "line 0 is not a canonical JSON object"),
    ],
)
def test_malformed_input_is_named(data, message):
    with pytest.raises(TraceIntegrityError, match=message):
        verify_chain(data)
