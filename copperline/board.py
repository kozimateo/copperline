"""Read a KiCad .kicad_pcb file (KiCad 5–8) into plain Python: outline, footprints with pads, tracks, vias, nets."""

import math
import re

TOK = re.compile(r'\(|\)|"(?:[^"\\]|\\.)*"|[^\s()"]+')


def sexpr(text):
    """Parse KiCad S-expression text into nested lists."""
    stack = [[]]
    for t in TOK.findall(text):
        if t == "(":
            stack.append([])
        elif t == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(t[1:-1].replace('\\"', '"') if t.startswith('"') else t)
    return stack[0][0]


def kids(node, name):
    """Return all child nodes of ``node`` with the given name."""
    return [c for c in node[1:] if isinstance(c, list) and c and c[0] == name]


def kid(node, name):
    """Return the first child node of ``node`` with the given name, or None."""
    return next(iter(kids(node, name)), None)


def num(x):
    """Convert a value to float, returning None when it is not numeric."""
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def xy(node):
    """Return the (x, y) coordinates stored in a position node."""
    return (num(node[1]), num(node[2])) if node else (0.0, 0.0)


def rot(p, deg):
    """Rotate point ``p`` by ``deg`` degrees around the origin."""
    a = math.radians(-deg)
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a))


def load(text):
    """Parse a .kicad_pcb file into tracks, vias, footprints, outline and nets."""
    root = sexpr(text)
    if root[0] != "kicad_pcb":
        raise ValueError("Not a KiCad PCB file.")
    nets = {int(n[1]): n[2] for n in kids(root, "net") if len(n) > 2}
    thick = num((kid(kid(root, "general") or [], "thickness") or [None, 1.6])[1]) or 1.6
    layers = [
        layer[1]
        for layer in (kid(root, "layers") or [])[1:]
        if isinstance(layer, list) and len(layer) > 1 and layer[1].endswith(".Cu")
    ]

    def netname(node):
        if not node:
            return ""
        return nets.get(int(node[1]), node[2] if len(node) > 2 else "")

    tracks, vias, outline, fps = [], [], [], []
    for s in kids(root, "segment"):
        tracks.append(
            {
                "a": xy(kid(s, "start")),
                "b": xy(kid(s, "end")),
                "w": num(kid(s, "width")[1]),
                "layer": kid(s, "layer")[1],
                "net": netname(kid(s, "net")),
            }
        )
    for v in kids(root, "via"):
        vias.append(
            {
                "at": xy(kid(v, "at")),
                "size": num(kid(v, "size")[1]),
                "drill": num(kid(v, "drill")[1]),
                "net": netname(kid(v, "net")),
            }
        )
    for g in (
        kids(root, "gr_line")
        + kids(root, "gr_rect")
        + kids(root, "gr_arc")
        + kids(root, "gr_circle")
    ):
        if (kid(g, "layer") or [None, ""])[1] != "Edge.Cuts":
            continue
        a, b = xy(kid(g, "start")), xy(kid(g, "end") or kid(g, "mid"))
        if g[0] == "gr_rect":
            outline += [(a, (b[0], a[1])), ((b[0], a[1]), b), (b, (a[0], b[1])), ((a[0], b[1]), a)]
        elif g[0] == "gr_circle":
            outline.append(("circle", a, math.dist(a, xy(kid(g, "end")))))
        else:
            outline.append((a, b))
    for f in kids(root, "footprint") + kids(root, "module"):
        at = kid(f, "at")
        pos = xy(at)
        ang = num(at[3]) if len(at) > 3 else 0.0
        ref = next((p[2] for p in kids(f, "property") if p[1] == "Reference"), None) or next(
            (t[2] for t in kids(f, "fp_text") if t[1] == "reference"), "?"
        )
        val = next((p[2] for p in kids(f, "property") if p[1] == "Value"), None) or next(
            (t[2] for t in kids(f, "fp_text") if t[1] == "value"), ""
        )
        pads = []
        for p in kids(f, "pad"):
            pat = kid(p, "at")
            off = rot(xy(pat), ang)
            sz = kid(p, "size")
            dr = kid(p, "drill")
            pads.append(
                {
                    "name": p[1],
                    "kind": p[2],
                    "at": (pos[0] + off[0], pos[1] + off[1]),
                    "size": (num(sz[1]), num(sz[2])) if sz else (0, 0),
                    "drill": num(dr[1])
                    if dr and num(dr[1])
                    else (num(dr[2]) if dr and len(dr) > 2 else None),
                    "net": netname(kid(p, "net")),
                    "layers": (kid(p, "layers") or ["", ""])[1:],
                }
            )
        fps.append(
            {
                "ref": ref,
                "value": val,
                "lib": f[1],
                "at": pos,
                "angle": ang,
                "layer": (kid(f, "layer") or [None, "F.Cu"])[1],
                "pads": pads,
            }
        )
    pts = (
        [p for seg in outline if seg[0] != "circle" for p in seg]
        or [t["a"] for t in tracks]
        or [(0, 0)]
    )
    bb = (
        min(p[0] for p in pts),
        min(p[1] for p in pts),
        max(p[0] for p in pts),
        max(p[1] for p in pts),
    )
    return {
        "nets": nets,
        "thickness": thick,
        "copper_layers": layers,
        "tracks": tracks,
        "vias": vias,
        "outline": outline,
        "footprints": fps,
        "bbox": bb,
    }
