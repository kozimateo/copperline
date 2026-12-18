"""Copperline CLI.

python cli.py board.kicad_pcb --fab JLCPCB --amps 2
python cli.py board.kicad_pcb --fix board.fixed.kicad_pcb
"""

import argparse
import sys

from copperline import board, checks, fix


def main():
    """Command-line entry point."""
    p = argparse.ArgumentParser(prog="copperline")
    p.add_argument("pcb")
    p.add_argument("--fab", default="JLCPCB", choices=list(checks.FABS))
    p.add_argument("--oz", type=float, default=1.0)
    p.add_argument("--amps", type=float, default=1.0)
    p.add_argument("--fix", metavar="OUT")
    a = p.parse_args()
    with open(a.pcb, encoding="utf-8") as fh:
        t = fh.read()
    b = board.load(t)
    s = checks.stats(b)
    iss = checks.review(b, a.fab, a.oz, a.amps)
    print(
        f"{a.pcb}: {s['size_mm'][0]}×{s['size_mm'][1]} mm · {s['copper_layers']} layers · {s['footprints']} parts · {s['tracks']} tracks · {s['vias']} vias"
    )
    for i in iss:
        print(
            f"  {i['severity']:<7} {i['rule']:<15} {i['msg']}"
            + (f"  → {i['fix']}" if i.get("fix") else "")
        )
    if a.fix:
        nt, ch = fix.apply(t, b["nets"], a.fab, a.oz, a.amps)
        with open(a.fix, "w", encoding="utf-8") as fh:
            fh.write(nt)
        print(
            f"\nwrote {a.fix}: {len(ch)} changes, {len(iss)} → {len(checks.review(board.load(nt), a.fab, a.oz, a.amps))} findings. Re-run DRC in KiCad."
        )
    sys.exit(1 if any(i["severity"] == "error" for i in iss) else 0)


if __name__ == "__main__":
    main()
