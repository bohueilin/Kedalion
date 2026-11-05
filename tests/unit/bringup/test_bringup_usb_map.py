from pathlib import Path

from kedalion.bringup.usb_map import appeared, location_to_string, parse_ioreg_usb

SAMPLE = (Path(__file__).resolve().parents[2] / "fixtures/bringup/ioreg_sample.txt").read_text()


def test_location_strings_match_pyserial():
    assert location_to_string(0x03120000) == "3-1.2"
    assert location_to_string(0x03100000) == "3-1"
    assert location_to_string(0x00100000) == "0-1"


def test_parse_sample():
    devices = parse_ioreg_usb(SAMPLE)
    assert [d.name for d in devices] == [
        "USB Single Serial",
        "USB2 Hub",
        "USB Single Serial",
        "USB Camera",
    ]
    adapters = [d for d in devices if (d.vid, d.pid) == (0x1A86, 0x55D3)]
    assert [(d.serial, d.location, d.controller) for d in adapters] == [
        ("5A46A00001", "0-1", "AppleT8132USBXHCI@00000000"),
        ("5A46A00002", "3-1.2", "AppleT8132USBXHCI@03000000"),
    ]
    assert adapters[1].parents == ("USB2 Hub",)
    assert adapters[1].link_speed_bps == 12_000_000
    camera = devices[-1]
    assert (camera.vid, camera.serial, camera.location) == (0x0C45, None, "3-1.3")


def test_appeared_reports_the_new_adapter():
    devices = parse_ioreg_usb(SAMPLE)
    before = [d for d in devices if d.serial != "5A46A00002"]
    assert [d.serial for d in appeared(before, devices)] == ["5A46A00002"]
