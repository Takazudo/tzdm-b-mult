"""Names and signal path printed on the panel. The positions come from layout.py; panel_art.py draws the rest."""
from __future__ import annotations

import layout as L
import panel_art as A

INPUTS = {refs[0]: f'IN {group}' for group, refs in L.GROUPS.items()}
# IN A stands between the logo and the washer of J1, 0.25 from the washer, so both inputs have smaller names than the outputs.
PANEL = A.Panel(
    'b-mult', L.PANEL_W, L.PANEL_H,
    [A.Part(r, 'in', x, y, INPUTS[r], L.JACK_BORE_D, dy=-5.45 if r == 'J1' else None, size=2.0) if r in INPUTS else A.Part(r, 'out', x, y, 'OUT', L.JACK_BORE_D)
     for r, (x, y, _) in L.JACKS.items()],
    [list(refs) for refs in L.GROUPS.values()])     # from the input down through its three outputs; 2HP has no room for a line beside the jacks
