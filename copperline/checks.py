"""Design review for a parsed board: fab limits, clearances, current capacity, acid traps, decoupling, mounting, test access."""

import math
import re
from collections import defaultdict

FABS = {  # manufacturer presets (standard service, mm)
    "JLCPCB": {
        "track": 0.127,
        "clearance": 0.127,
        "via_drill": 0.3,
        "via_size": 0.45,
        "annular": 0.13,
        "hole": 0.3,
        "edge": 0.3,
    },
    "PCBWay": {
        "track": 0.1,
        "clearance": 0.1,
        "via_drill": 0.2,
        "via_size": 0.4,
        "annular": 0.15,
        "hole": 0.2,
        "edge": 0.25,
    },
    "OSH Park": {
        "track": 0.152,
        "clearance": 0.152,
        "via_drill": 0.254,
        "via_size": 0.508,
        "annular": 0.127,
        "hole": 0.254,
        "edge": 0.381,
    },
    "Eurocircuits": {
        "track": 0.125,
        "clearance": 0.125,
        "via_drill": 0.25,
        "via_size": 0.5,
        "annular": 0.125,
        "hole": 0.25,
        "edge": 0.4,
    },
}
POWER = re.compile(
    r"^(\+?\d+V\d*|VCC|VDD|VBUS|VBAT|VIN|V\+|PWR|\+?\d+V|\d+V\d+|VSYS|VMOT|VM)$", re.I
)
GND = re.compile(r"^(GND|AGND|DGND|PGND|VSS|0V|GNDPWR)$", re.I)


def seg_dist(p, a, b):
    """Return the shortest distance from point ``p`` to segment ``a``-``b``."""
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def segseg(a1, a2, b1, b2):
    """Return the shortest distance between two segments."""

    def ccw(a, b, c):
        return (c[1] - a[1]) * (b[0] - a[0]) - (b[1] - a[1]) * (c[0] - a[0])

    if (ccw(a1, b1, b2) > 0) != (ccw(a2, b1, b2) > 0) and (ccw(a1, a2, b1) > 0) != (
        ccw(a1, a2, b2) > 0
    ):
        return 0.0
    return min(
        seg_dist(a1, b1, b2), seg_dist(a2, b1, b2), seg_dist(b1, a1, a2), seg_dist(b2, a1, a2)
    )


def ipc2221_amps(width_mm, oz=1.0, rise_c=10, outer=True):
    """IPC-2221 current capacity of a trace."""
    k = 0.048 if outer else 0.024
    area_mil2 = (width_mm / 0.0254) * (oz * 1.378)
    return k * rise_c**0.44 * area_mil2**0.725


def review(b, fab="JLCPCB", oz=1.0, power_amps=1.0, decap_mm=6.0):
    """Run all design checks on a parsed board and return the findings."""
    F = FABS[fab]
    out = []

    def add(sev, rule, msg, at=None, fix=None):
        out.append({"severity": sev, "rule": rule, "msg": msg, "at": at, "fix": fix})

    T = b["tracks"]
    # --- fab limits ---
    for t in T:
        if t["w"] < F["track"] - 1e-6:
            add(
                "error",
                "min-track",
                f"Track {t['w']:.3f} mm on {t['net'] or 'no net'} is below {fab}'s {F['track']} mm minimum",
                mid(t),
                f"Widen to ≥ {F['track']} mm",
            )
    for v in b["vias"]:
        ring = (v["size"] - v["drill"]) / 2
        if v["drill"] < F["via_drill"] - 1e-6:
            add(
                "error",
                "via-drill",
                f"Via drill {v['drill']} mm below {F['via_drill']} mm",
                v["at"],
                f"Use ≥ {F['via_drill']} mm drill",
            )
        if ring < F["annular"] - 1e-6:
            add(
                "error",
                "annular-ring",
                f"Via annular ring {ring:.3f} mm below {F['annular']} mm",
                v["at"],
                f"Via size ≥ {v['drill'] + 2 * F['annular']:.2f} mm",
            )
    for fp in b["footprints"]:
        for p in fp["pads"]:
            if p["drill"] and p["drill"] < F["hole"] - 1e-6:
                add(
                    "error",
                    "min-hole",
                    f"{fp['ref']} pad {p['name']} hole {p['drill']} mm below {F['hole']} mm",
                    p["at"],
                )
    # --- board outline and edge clearance ---
    if not b["outline"]:
        add(
            "error",
            "no-outline",
            "No board outline on Edge.Cuts",
            None,
            "Draw the board edge on the Edge.Cuts layer",
        )
    else:
        x0, y0, x1, y1 = b["bbox"]
        for t in T:
            for p in (t["a"], t["b"]):
                e = min(p[0] - x0, x1 - p[0], p[1] - y0, y1 - p[1]) - t["w"] / 2
                if e < F["edge"]:
                    add(
                        "warning",
                        "edge-clearance",
                        f"Copper {e:.2f} mm from the board edge (min {F['edge']} mm)",
                        p,
                        "Pull the track inward",
                    )
                    break
    # --- clearance between different nets on the same layer (grid-bucketed) ---
    grid = defaultdict(list)
    G = 2.0
    for i, t in enumerate(T):
        for gx in range(
            int(min(t["a"][0], t["b"][0]) // G), int(max(t["a"][0], t["b"][0]) // G) + 1
        ):
            for gy in range(
                int(min(t["a"][1], t["b"][1]) // G), int(max(t["a"][1], t["b"][1]) // G) + 1
            ):
                grid[(t["layer"], gx, gy)].append(i)
    seen = set()
    for cell in grid.values():
        for i in cell:
            for j in cell:
                if j <= i or (i, j) in seen:
                    continue
                seen.add((i, j))
                a, c = T[i], T[j]
                if a["net"] == c["net"] and a["net"]:
                    continue
                gap = segseg(a["a"], a["b"], c["a"], c["b"]) - (a["w"] + c["w"]) / 2
                if gap < F["clearance"] - 1e-6:
                    add(
                        "error" if gap <= 0 else "error",
                        "clearance",
                        f"{'Short' if gap <= 0 else f'{gap:.3f} mm gap'} between {a['net'] or '?'} and {c['net'] or '?'} on {a['layer']}",
                        mid(a),
                        f"Keep ≥ {F['clearance']} mm",
                    )
    # --- current capacity on power nets ---
    for t in T:
        if POWER.match(t["net"] or "") or GND.match(t["net"] or ""):
            amps = ipc2221_amps(t["w"], oz, outer=t["layer"] in ("F.Cu", "B.Cu"))
            if amps < power_amps * 0.97:
                need = next(
                    w / 100 for w in range(10, 400) if ipc2221_amps(w / 100, oz) >= power_amps
                )
                add(
                    "warning",
                    "current",
                    f"{t['net']} track {t['w']} mm carries ~{amps:.2f} A at +10 °C (needs {power_amps} A)",
                    mid(t),
                    f"Widen to ≥ {need:.2f} mm or use a pour",
                )
    # --- acid traps: acute angles between connected segments of a net ---
    ends = defaultdict(list)
    for t in T:
        for p, q in ((t["a"], t["b"]), (t["b"], t["a"])):
            ends[(round(p[0], 3), round(p[1], 3), t["layer"])].append((p, q))
    for (x, y, layer), lst in ends.items():
        if len(lst) != 2:
            continue
        (p, q1), (_, q2) = lst
        v1 = (q1[0] - p[0], q1[1] - p[1])
        v2 = (q2[0] - p[0], q2[1] - p[1])
        n = math.hypot(*v1) * math.hypot(*v2)
        if n and math.degrees(math.acos(max(-1, min(1, (v1[0] * v2[0] + v1[1] * v2[1]) / n)))) < 89:
            add(
                "warning",
                "acute-angle",
                f"Acute trace corner on {layer}: can trap etchant",
                (x, y),
                "Use 45° or 90° corners",
            )
    # --- decoupling capacitors near ICs ---
    caps = [f for f in b["footprints"] if f["ref"].upper().startswith("C")]
    for f in b["footprints"]:
        if not f["ref"].upper().startswith("U"):
            continue
        pwr = [p for p in f["pads"] if POWER.match(p["net"] or "")]
        if not pwr:
            continue
        d = min(
            (
                math.dist(p["at"], cp["at"])
                for p in pwr
                for c in caps
                for cp in c["pads"]
                if cp["net"] == p["net"]
            ),
            default=None,
        )
        if d is None:
            add(
                "error",
                "decoupling",
                f"{f['ref']} ({f['value']}) has no capacitor on {pwr[0]['net']}",
                f["at"],
                "Add 100 nF next to each supply pin",
            )
        elif d > decap_mm:
            add(
                "warning",
                "decoupling",
                f"{f['ref']} nearest decoupling cap is {d:.1f} mm away",
                f["at"],
                f"Move it within {decap_mm} mm of the supply pin",
            )
    # --- mechanical and test access ---
    holes = [
        f for f in b["footprints"] if f["ref"].upper().startswith("H") or "MountingHole" in f["lib"]
    ]
    if not holes:
        add("info", "mounting", "No mounting holes", None, "Add M2.5/M3 holes in the corners")
    if not any(f["ref"].upper().startswith(("TP", "J")) for f in b["footprints"]):
        add(
            "info",
            "test-points",
            "No connectors or test points for power and ground",
            None,
            "Add test points on supplies",
        )
    sev = {"error": 0, "warning": 1, "info": 2}
    out.sort(key=lambda i: sev[i["severity"]])
    for k, i in enumerate(out, 1):
        i["id"] = f"CL-{k:03d}"
    return out


def mid(t):
    """Return the midpoint of a track."""
    return ((t["a"][0] + t["b"][0]) / 2, (t["a"][1] + t["b"][1]) / 2)


def stats(b):
    """Return summary counts and dimensions for a parsed board."""
    x0, y0, x1, y1 = b["bbox"]
    length = defaultdict(float)
    for t in b["tracks"]:
        length[t["layer"]] += math.dist(t["a"], t["b"])
    return {
        "size_mm": [round(x1 - x0, 1), round(y1 - y0, 1)],
        "copper_layers": len(b["copper_layers"]) or 2,
        "footprints": len(b["footprints"]),
        "pads": sum(len(f["pads"]) for f in b["footprints"]),
        "tracks": len(b["tracks"]),
        "vias": len(b["vias"]),
        "nets": len([n for n in b["nets"].values() if n]),
        "track_mm": {k: round(v, 1) for k, v in length.items()},
        "thickness": b["thickness"],
    }
