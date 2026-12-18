"""Generates samples/sensor-node.kicad_pcb: a small board with a few deliberate mistakes for the demo."""

import uuid

nets = ["", "GND", "VBUS", "+3V3", "SDA", "SCL", "LED", "EN", "TX", "RX"]
N = {n: i for i, n in enumerate(nets)}
out = [
    '(kicad_pcb (version 20240108) (generator "copperline-demo")',
    "  (general (thickness 1.6))",
    '  (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (36 "B.SilkS" user) (37 "F.SilkS" user) (44 "Edge.Cuts" user))',
]
out += [f'  (net {i} "{n}")' for i, n in enumerate(nets)]


def u():
    return f'(uuid "{uuid.uuid4()}")'


def fp(lib, ref, val, x, y, pads, ang=0):
    s = [
        f'  (footprint "{lib}" (layer "F.Cu") (at {x} {y} {ang}) {u()}',
        f'    (property "Reference" "{ref}" (at 0 -3 0) (layer "F.SilkS"))',
        f'    (property "Value" "{val}" (at 0 3 0) (layer "F.Fab"))',
    ]
    for name, px, py, w, h, net, kind in pads:
        drill = f" (drill {kind[1]})" if isinstance(kind, tuple) else ""
        k = "thru_hole circle" if isinstance(kind, tuple) else "smd rect"
        lay = '"*.Cu" "*.Mask"' if drill else '"F.Cu" "F.Paste" "F.Mask"'
        s.append(
            f'    (pad "{name}" {k} (at {px} {py}) (size {w} {h}){drill} (layers {lay}) (net {N[net]} "{net}"))'
        )
    out.append("\n".join(s) + "\n  )")


def seg(a, b, w, net, layer="F.Cu"):
    out.append(
        f'  (segment (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (width {w}) (layer "{layer}") (net {N[net]}) {u()})'
    )


def via(a, size, drill, net):
    out.append(
        f'  (via (at {a[0]} {a[1]}) (size {size}) (drill {drill}) (layers "F.Cu" "B.Cu") (net {N[net]}) {u()})'
    )


for a, b in [
    ((100, 100), (150, 100)),
    ((150, 100), (150, 140)),
    ((150, 140), (100, 140)),
    ((100, 140), (100, 100)),
]:
    out.append(
        f'  (gr_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width 0.1) (type default)) (layer "Edge.Cuts") {u()})'
    )

fp(
    "Connector_USB:USB_Micro-B",
    "J1",
    "USB",
    104,
    120,
    [("1", -1.3, -1.5, 0.4, 1.4, "VBUS", "smd"), ("5", 1.3, -1.5, 0.4, 1.4, "GND", "smd")],
    90,
)
fp(
    "Package_TO_SOT_SMD:SOT-223-3",
    "U1",
    "AMS1117-3.3",
    114,
    112,
    [
        ("1", -2.3, 3.15, 1.0, 1.8, "GND", "smd"),
        ("2", 0, 3.15, 1.0, 1.8, "+3V3", "smd"),
        ("3", 2.3, 3.15, 1.0, 1.8, "VBUS", "smd"),
    ],
)
fp(
    "Package_DFN_QFN:QFN-32",
    "U2",
    "ESP32-C3",
    132,
    120,
    [
        ("1", -2.5, -1, 0.3, 0.8, "+3V3", "smd"),
        ("2", -2.5, 0, 0.3, 0.8, "EN", "smd"),
        ("3", -2.5, 1, 0.3, 0.8, "GND", "smd"),
        ("4", 2.5, -1, 0.3, 0.8, "SDA", "smd"),
        ("5", 2.5, 0, 0.3, 0.8, "SCL", "smd"),
        ("6", 2.5, 1, 0.3, 0.8, "LED", "smd"),
    ],
)
fp(
    "Capacitor_SMD:C_0603",
    "C1",
    "100nF",
    128,
    115,
    [("1", -0.8, 0, 0.9, 0.9, "+3V3", "smd"), ("2", 0.8, 0, 0.9, 0.9, "GND", "smd")],
)
fp(
    "Capacitor_SMD:C_0805",
    "C2",
    "10uF",
    125,
    133,
    [("1", -1, 0, 1.2, 1.2, "VBUS", "smd"), ("2", 1, 0, 1.2, 1.2, "GND", "smd")],
)
fp(
    "Sensor:BME280",
    "U3",
    "BME280",
    143,
    108,
    [
        ("1", -1, 0, 0.4, 0.6, "+3V3", "smd"),
        ("2", 0, 0, 0.4, 0.6, "SDA", "smd"),
        ("3", 1, 0, 0.4, 0.6, "SCL", "smd"),
        ("4", 0, 1.2, 0.4, 0.6, "GND", "smd"),
    ],
)
fp(
    "LED_SMD:LED_0603",
    "D1",
    "green",
    143,
    132,
    [("1", -0.8, 0, 0.8, 0.8, "LED", "smd"), ("2", 0.8, 0, 0.8, 0.8, "GND", "smd")],
)

seg((105.5, 118.7), (116.3, 115.15), 0.2, "VBUS")  # USB 5 V on a 0.2 mm track: current warning
seg((114, 115.15), (129.5, 119), 0.3, "+3V3")
seg((129.5, 119), (127.2, 115), 0.3, "+3V3")
seg((134.5, 119), (142, 108), 0.1, "SDA")  # 0.1 mm: below JLCPCB minimum
seg((134.5, 120), (142.15, 108.1), 0.2, "SCL")  # converges on SDA: clearance error
seg((134.5, 121), (140, 126), 0.2, "LED")
seg((140, 126), (139, 121.5), 0.2, "LED")  # sharp turn back: acute angle
seg((139, 121.5), (142.2, 132), 0.2, "LED")
seg((101, 104), (148, 104), 0.25, "EN")  # 1 mm from the edge... and fine
seg((100.2, 136), (120, 136), 0.25, "GND")  # 0.2 mm from the edge
via((120, 136), 0.4, 0.2, "GND")  # 0.2 mm drill, thin ring
via((131, 126), 0.6, 0.3, "GND")
out.append(")")
with open(__file__.replace("make_demo.py", "sensor-node.kicad_pcb"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(out) + "\n")
