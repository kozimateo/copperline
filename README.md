<h1 align="center">COPPERLINE</h1>
<p align="center"><b>Design review for KiCad boards before you pay for fabrication.</b><br>Open a <code>.kicad_pcb</code> and Copperline checks it against your fab's limits and against the mistakes that cost a second board spin: thin power traces, missing decoupling, acid traps and copper too close to the edge. Then it writes a corrected copy.</p>

![Copperline: board render with numbered findings and the review panel](docs/hero.webp)

## Checks

| Rule | What it catches |
|---|---|
| `min-track`, `via-drill`, `annular-ring`, `min-hole` | Anything below the fab's limits. Presets for **JLCPCB, PCBWay, OSH Park and Eurocircuits** |
| `clearance` | Different nets on the same layer closer than allowed, including shorts (segment-to-segment geometry, grid-bucketed) |
| `edge-clearance`, `no-outline` | Copper too close to the board edge; a missing Edge.Cuts outline |
| `current` | Power and ground traces too thin for the current you set: IPC-2221 for 1 or 2 oz copper at +10 °C, with the width you need |
| `acute-angle` | Trace corners under 90°, where etchant gets trapped |
| `decoupling` | ICs with supply pins and no capacitor on that net, or one too far from the pin |
| `mounting`, `test-points` | No mounting holes; no connectors or test points to probe power |

## Fix, then iterate

**Fix what can be fixed** rewrites the board file: it widens tracks below the fab minimum, sizes power and ground traces for your current, and enlarges undersized vias. It never moves geometry. The fixed board is checked again; on the sample, the findings drop from 14 to 9. What remains (clearance, routing, placement) is listed for you to resolve in KiCad.

## Use

```sh
pip install -r requirements.txt
python run.py                                    # http://127.0.0.1:8118 · "Sample board" or open your file
python cli.py board.kicad_pcb --fab PCBWay --amps 2 --fix board.fixed.kicad_pcb
python -m pytest -q
```

The CLI exits with code 1 on errors, so it can gate a CI pipeline before Gerbers are generated. It reads KiCad 5 to 8 files (`module` and `footprint`). `samples/make_demo.py` builds the sample board, a small ESP32-C3 sensor node with deliberate mistakes.

## Limits

Copperline complements KiCad's own DRC; it does not replace it. It covers tracks, vias, pads and outline, not zones/pours or differential-pair rules. Always run DRC after applying a fix.

[AGPL-3.0](LICENSE)
