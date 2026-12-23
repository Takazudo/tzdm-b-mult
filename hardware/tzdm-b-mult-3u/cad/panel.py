"""Names and signal path printed on the panel. The positions come from layout.py; panel_art.py draws the rest."""
from __future__ import annotations

import layout as L
import panel_art as A

LANE = 12.6                                 # from the input down to its three outputs, right of the jacks
Y = {r: y for r, (_, y, _) in L.JACKS.items()}
INPUTS = {refs[0]: f'IN {group}' for group, refs in L.GROUPS.items()}
PANEL = A.Panel(
    'b-mult', L.PANEL_W, L.PANEL_H,
    [A.Part(r, 'in' if r in INPUTS else 'out', x, y, INPUTS.get(r, 'OUT'), L.JACK_BORE_D) for r, (x, y, _) in L.JACKS.items()],
    [path for a, b, c, d in L.GROUPS.values() for path in ([a, (LANE, Y[a]), (LANE, Y[d]), d], [(LANE, Y[b]), b], [(LANE, Y[c]), c])])
