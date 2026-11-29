"""Read in-process host timing evidence for a spawned simulated policy request."""


def request_phases(issue_ns, child_start_ns, child_end_ns, receipt_ns):
    """Use the shared monotonic clock; each scheduling and transport cost stays in its phase."""
    stamps = (issue_ns, child_start_ns, child_end_ns, receipt_ns)
    if any(type(v) is not int or v < 0 for v in stamps) or tuple(sorted(stamps)) != stamps:
        raise ValueError("expected four ordered nonnegative integer host stamps")
    return {
        "before_child_ns": child_start_ns - issue_ns,
        "child_compute_ns": child_end_ns - child_start_ns,
        "after_child_ns": receipt_ns - child_end_ns,
        "round_trip_ns": receipt_ns - issue_ns,
    }
