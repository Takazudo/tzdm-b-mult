"""Geometry of the 3U front board and panel: the only maintained source, with stack.py for what both boards share. Standard library only.

Front-view panel millimetres, X right, Y down, origin at the top left corner of the panel. Rear parts and tracks are
therefore given as seen through the board. The board carries the jacks on the front, and on the rear the plugs and spacers
that hold the core board (../../tzdm-b-mult-3u-core).
"""
from __future__ import annotations

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'shared/gen'))
from stack import (BEHIND, BOARD_H, BOARD_T, BOARD_W, BOARD_X, BOARD_Y, CONNECTORS, GAP, GROUPS, HP, HP_PITCH, JACK_PITCH, JACK_X,  # noqa: E402, F401
                   JACKS, PANEL_H, PANEL_W, SPACERS)

VARIANT = 'tzdm-b-mult-3u'
REVISION = 'r2'

PANEL_T = 1.5                       # black anodised aluminium: https://tzdm.zudolab.dev/docs/architecture/panels/
FIX_L, FIX_D = 5.2, 3.2             # M3 slots, long side across the panel
FIX = {'H1': (6.295, 3.0), 'H2': (3.505, 125.5)}    # top right and bottom left; logo and name use the other two corners
JACK_BORE_D = 7.0                   # thread 6.0; the washer in front hides the rest: https://tzdm.zudolab.dev/docs/architecture/panels/

F, B = 'F.Cu', 'B.Cu'
SIGNAL = 0.3
TIP, SWITCH = 4.92, -3.38           # pads of the jack, from its axis
PLUG_X, PLUG_UP, PLUG_DOWN = 2.54, -1.33, 1.87      # pads of a plug, from the axis of the jack in front of it: pins 1 and 3 up, pin 2 down
LINK_X = 8.35                       # IN_A down the front, right of the jack pads and the spacers

# Plug pin 1 goes to the tip of a neighbour. Pin 2 sits at the tip pad of its own jack. Pin 3 is ground.
NEIGHBOUR = {'P1': 'J2', 'P2': 'J4', 'P3': 'J6', 'P4': 'J7'}
NETS = {'J1': 'IN_A', 'J2': 'OUT_A1', 'J3': 'OUT_A2', 'J4': 'OUT_A3', 'J5': 'IN_B', 'J6': 'OUT_B1', 'J7': 'OUT_B2', 'J8': 'OUT_B3'}
NEAR = 0.6                          # level part of a track at a tip or switch pad, so that it clears the sleeve pad beside it
STITCH = []


def positions() -> dict[str, tuple[float, float, float]]:
    return JACKS | CONNECTORS | SPACERS


def copper():
    """(tracks, vias) of the whole board. Tracks: (net, layer, width, points). Vias: (net, x, y)."""
    tracks, x = [], JACK_X + PLUG_X
    for plug, own in BEHIND.items():
        y, to = JACKS[own][1], NEIGHBOUR[plug]
        tip = JACKS[to][1] + TIP
        bend = tip - PLUG_X + NEAR if tip > y else tip + PLUG_X - NEAR
        tracks += [(f'/FRONT/{NETS[own]}', B, SIGNAL, [(JACK_X, y + PLUG_DOWN), (JACK_X, y + TIP)]),
                   (f'/FRONT/{NETS[to]}', B, SIGNAL, [(x, y + PLUG_UP), (x, bend), (JACK_X + NEAR, tip), (JACK_X, tip)])]
    # An unpatched B follows A through the switch contact of J5.
    a, b, dx = JACKS['J1'][1] + TIP, JACKS['J5'][1] + SWITCH, LINK_X - JACK_X
    tracks.append(('/FRONT/IN_A', F, SIGNAL, [(JACK_X, a), (JACK_X + NEAR, a), (LINK_X, a + dx - NEAR), (LINK_X, b - dx + NEAR), (JACK_X + NEAR, b), (JACK_X, b)]))
    return tracks, [('GND', x, y) for x, y in STITCH]


POUR_INSET = 0.4
