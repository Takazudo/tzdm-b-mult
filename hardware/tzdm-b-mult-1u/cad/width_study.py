#!/usr/bin/env python3
"""Do four HYCW-PJ301CM-146B jacks and the 2x5 power header fit a 1U face of a given width? (standard library only)

    python3 hardware/tzdm-b-mult-1u/cad/width_study.py

The jacks stand in two facing columns of two, sleeve terminals inward, as on tzdm-p-mult-1u. The header needs a strip
of pad copper beside the jack bodies on the front, because it is soldered there. Two tests per width:

  drawn    the committed spacing, with the clearances listed in CLEARANCES
  packed   everything pushed together with zero clearance in the full face, with the header strip upright beside the
           columns or lying above or below them. More generous than any buildable board of this pattern.

The packed test covers this jack pattern only. It does not prove that no other arrangement exists.
"""
from __future__ import annotations

from pathlib import Path
import sys

sys.dont_write_bytecode = True
CAD = Path(__file__).resolve().parent
sys.path[:0] = [str(CAD), str(CAD.parents[1] / 'shared/gen')]
import layout as L  # noqa: E402
import model_geometry as G  # noqa: E402
import spec  # noqa: E402

FACES = {5: 25.00, 6: 30.00}   # 5HP: the tzdm-p-mult-1u panel; 6HP: Doepfer's width table
CLEARANCES = {'jack body to board edge': 0.30, 'jack body to header copper': 0.25, 'header copper to board edge': 0.30}
FACE_MARGIN = 0.10             # board to panel side edge
EPS = 1e-6


def strip() -> tuple[float, float]:
    """Width and length of the header's pad copper."""
    pads = [G.pad_shape(n, spec.HEADER_FP) for n in G.pads(spec.HEADER_FP)]
    pads = [('rect', s[1] - s[3] / 2, s[2] - s[3] / 2, s[1] + s[3] / 2, s[2] + s[3] / 2) if s[0] == 'circle' else s for s in pads]
    return max(s[3] for s in pads) - min(s[1] for s in pads), max(s[4] for s in pads) - min(s[2] for s in pads)


def drawn_spare(face: float) -> float:
    """Width left over with the committed jack block and the listed clearances; negative means short."""
    bodies = [G.place(G.BODY, *j) for j in L.JACKS.values()]
    block = max(b[3] for b in bodies) - min(b[1] for b in bodies)
    return face - 2 * FACE_MARGIN - block - strip()[0] - sum(CLEARANCES.values())


def packed(face: float) -> tuple[float, float]:
    """(spare width with the strip upright, spare height with it lying), zero clearance."""
    b, s = G.BODY, G.pad_shape('S')
    width = 2 * (b[4] - b[2]) + (b[2] - s[2])   # two bodies and one sleeve pad between the columns
    height = 2 * (b[3] - b[1]) + (s[3] - s[1])  # two bodies, and a stagger of one sleeve pad so that the pads pass
    across, _ = strip()
    upright = face - width - across if height <= L.RAIL_OPENING else -1.0
    lying = L.RAIL_OPENING - height - across if width <= face else -1.0
    return upright, lying


def main() -> int:
    ok = True
    for hp, face in FACES.items():
        drawn, (upright, lying) = drawn_spare(face), packed(face)
        want = hp == 6
        good = (drawn >= -EPS) == want and (max(upright, lying) >= -EPS) == want
        ok &= good
        print(f'{"PASS" if good else "FAIL"} {hp}HP ({face:.2f}) {"fits" if want else "does not fit"}: '
              f'drawn spacing {drawn:+.2f} mm; packed with no clearance {upright:+.2f} mm wide or {lying:+.2f} mm high')
    if L.PANEL_W != FACES[6]:
        ok = False
        print(f'FAIL layout.py uses a {L.PANEL_W} panel, not 6HP')
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
