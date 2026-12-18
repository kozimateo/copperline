"""Write a corrected copy of the board: widen thin and under-rated tracks, enlarge undersized vias. Geometry is not rerouted,
so re-run DRC in KiCad afterwards; Copperline reports what it changed."""

import re

from .checks import FABS, GND, POWER, ipc2221_amps

SEG = re.compile(r"\(segment\b.*?\(uuid [^)]*\)\s*\)|\(segment\b(?:[^()]|\([^()]*\))*\)", re.S)
VIA = re.compile(r"\(via\b(?:[^()]|\([^()]*\))*\)", re.S)


def apply(text, nets, fab="JLCPCB", oz=1.0, power_amps=1.0):
    """Widen tracks and enlarge vias to meet fab limits; return the new text and the changes."""
    F = FABS[fab]
    changes = []

    def name(match):
        return nets.get(int(match.group(1)), "") if match else ""

    need = next(w / 100 for w in range(10, 400) if ipc2221_amps(w / 100, oz) >= power_amps)

    def seg(m):
        s = m.group(0)
        w = float(re.search(r"\(width ([\d.]+)\)", s).group(1))
        net = name(re.search(r"\(net (\d+)", s))
        target = max(w, F["track"])
        if POWER.match(net) or GND.match(net):
            target = max(target, need)
        if target > w + 1e-9:
            changes.append({"kind": "track", "net": net, "before": w, "after": round(target, 3)})
            s = re.sub(r"\(width [\d.]+\)", f"(width {target:.3f})", s, count=1)
        return s

    def via(m):
        s = m.group(0)
        size = float(re.search(r"\(size ([\d.]+)\)", s).group(1))
        drill = float(re.search(r"\(drill ([\d.]+)\)", s).group(1))
        nd = max(drill, F["via_drill"])
        ns = max(size, nd + 2 * F["annular"], F["via_size"])
        if nd > drill or ns > size:
            changes.append(
                {
                    "kind": "via",
                    "net": name(re.search(r"\(net (\d+)", s)),
                    "before": f"{size}/{drill}",
                    "after": f"{ns:.2f}/{nd:.2f}",
                }
            )
            s = re.sub(r"\(size [\d.]+\)", f"(size {ns:.2f})", s, count=1)
            s = re.sub(r"\(drill [\d.]+\)", f"(drill {nd:.2f})", s, count=1)
        return s

    text = SEG.sub(seg, text)
    text = VIA.sub(via, text)
    return text, changes
