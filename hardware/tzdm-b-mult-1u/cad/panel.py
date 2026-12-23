"""Names and signal path printed on the panel. The positions come from layout.py; panel_art.py draws the rest."""
from __future__ import annotations

import layout as L
import panel_art as A

MID, LANE = L.PANEL_H / 2, sum(L._X) / 2    # the lane between the two columns
Y = {r: y for r, (_, y, _) in L.JACKS.items()}
PANEL = A.Panel(
    'b-mult', L.PANEL_W, L.PANEL_H,
    [A.Part(r, 'in' if r == 'J1' else 'out', x, y, 'IN' if r == 'J1' else 'OUT', L.JACK_BORE_D, dy=5.6 if y > MID else -5.6)
     for r, (x, y, _) in L.JACKS.items()],  # names outside the rows
    [['J1', (LANE, Y['J1']), (LANE, Y['J4']), 'J4'], [(LANE, Y['J2']), 'J2'], [(LANE, Y['J3']), 'J3']])
