from pathlib import Path

from copperline import board, checks, fix

PCB = (Path(__file__).parent.parent / "samples" / "sensor-node.kicad_pcb").read_text()


def test_parses_sample():
    b = board.load(PCB)
    s = checks.stats(b)
    assert s["size_mm"] == [50.0, 40.0] and s["footprints"] == 7 and s["vias"] == 2
    u2 = next(f for f in b["footprints"] if f["ref"] == "U2")
    assert u2["value"] == "ESP32-C3" and len(u2["pads"]) == 6


def test_finds_planted_mistakes():
    rules = {i["rule"] for i in checks.review(board.load(PCB))}
    assert {
        "min-track",
        "via-drill",
        "annular-ring",
        "clearance",
        "current",
        "edge-clearance",
        "decoupling",
        "mounting",
    } <= rules


def test_fab_presets_differ():
    b = board.load(PCB)
    assert len(checks.review(b, "PCBWay")) < len(
        checks.review(b, "JLCPCB")
    )  # PCBWay allows 0.1 mm tracks and 0.2 mm drills


def test_ipc2221_monotonic():
    assert checks.ipc2221_amps(0.5) > checks.ipc2221_amps(0.25) > 0 and checks.ipc2221_amps(
        0.25, oz=2
    ) > checks.ipc2221_amps(0.25)


def test_fix_reduces_findings_and_stays_parseable():
    b = board.load(PCB)
    nt, ch = fix.apply(PCB, b["nets"])
    b2 = board.load(nt)
    assert ch and len(checks.review(b2)) < len(checks.review(b))
    assert not any(
        i["rule"] in ("min-track", "via-drill", "annular-ring", "current")
        for i in checks.review(b2)
    )
