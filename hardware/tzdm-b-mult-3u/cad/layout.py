"""Geometry of the 3U board and panel: the only maintained source. Standard library only.

Front-view panel millimetres, X right, Y down, origin at the top left corner of the panel. Rear parts and tracks are
therefore given as seen through the board. Both groups use one layout: everything of group B is group A moved down by
GROUP_PITCH, and group() below holds the group A coordinates.
"""
from __future__ import annotations

VARIANT = 'tzdm-b-mult-3u'
REVISION = 'r1'
GROUPS = {'A': ('J1', 'J2', 'J3', 'J4'), 'B': ('J5', 'J6', 'J7', 'J8')}

# Panel height and slot Y: Doepfer A-100 construction details (https://doepfer.de/a100_man/a100m_e.htm).
# Its width table has no 3HP row, so 14.90 on the 15.24 pitch is a project choice (as studied for tzdm-ao).
HP = 3
HP_PITCH = 5.08
PANEL_W, PANEL_H = 14.90, 128.50
PANEL_T = 1.5                       # black anodised aluminium: https://tzdm.zudolab.dev/docs/architecture/panels/
FIX_L, FIX_D = 5.2, 3.2             # M3 slots, long side across the panel
FIX = {'H1': (11.395, 3.0), 'H2': (3.505, 125.5)}   # top right and bottom left; logo and name use the other two corners
JACK_BORE_D = 7.0                   # thread 6.0; the washer in front hides the rest: https://tzdm.zudolab.dev/docs/architecture/panels/

BOARD_T = 1.6
BOARD_W, BOARD_H = 14.5, 109.8      # 110 is the project height limit; 0.2 is left for the routed edge
BOARD_X = ((PANEL_W - BOARD_W) / 2, (PANEL_W + BOARD_W) / 2)
BOARD_Y = ((PANEL_H - BOARD_H) / 2, (PANEL_H + BOARD_H) / 2)

JACK_X = 4.80
JACK_Y0 = 17.07
JACK_PITCH = 13.68
GROUP_PITCH = 4 * JACK_PITCH
# reference: (x, y, KiCad rotation); rotation 0 has the sleeve pad up
JACKS = {ref: (JACK_X, round(JACK_Y0 + JACK_PITCH * i, 3), 0.0)
         for i, ref in enumerate(r for refs in GROUPS.values() for r in refs)}

HEADER_X, HEADER_Y = 11.72, 72.0    # middle of the header; pins 1-2 (-12 V) at the bottom
U_X, U_Y = 11.3, 45.27              # group A op amp, pins 1-7 along its top row
R_X = 1.5                           # output resistors, left of the jack tips

F, B = 'F.Cu', 'B.Cu'
SIGNAL, RAIL, POWER = 0.25, 0.3, 0.8


def _references(index: int) -> dict[str, str]:
    """Group A reference to the reference in this group."""
    count = {'U': 1, 'R': 8, 'C': 5, 'D': 1}
    names = ['U1', 'D3', *(f'R{n}' for n in range(1, 9)), *(f'C{n}' for n in range(3, 8))]
    return {r: f'{r[0]}{int(r[1:]) + index * count[r[0]]}' for r in names}


_GROUP_PARTS = {
    'U1': (U_X, U_Y, 270),
    'C3': (8.6, 40.65, 0), 'R6': (8.6, 39.15, 0),           # OUT 1 loop, at pins 1-2
    'C4': (13.1, 40.65, 180), 'R7': (13.1, 39.15, 180),     # OUT 2 loop, at pins 6-7
    'C5': (13.1, 49.89, 180), 'R8': (13.1, 51.39, 180),     # OUT 3 loop, at pins 8-9
    'C6': (10.85, 39.9, 90), 'C7': (10.85, 50.64, 90),
    'D3': (6.2, U_Y, 0), 'R2': (3.54, U_Y, 270), 'R1': (7.1, 21.17, 90),
    'R3': (R_X, 33.8, 270), 'R4': (R_X, 47.5, 270), 'R5': (R_X, 61.2, 270),
}
_POWER_PARTS = {
    'P1': (HEADER_X - 1.27, HEADER_Y + 5.08, 0),
    'D1': (12.6, 59.5, 270), 'F1': (9.7, 56.0, 90), 'C1': (9.7, 60.65, 270),
    'D2': (12.6, 85.6, 270), 'F2': (9.7, 89.1, 270), 'C2': (9.7, 84.4, 270),
}


def _group_copper(tip: str, name: str):
    """(tracks, vias) of one group in group A coordinates. Tracks: (net, layer, width, points). Vias: (net, x, y)."""
    n = lambda s: f'/{name}/{s}'
    t = [
        # Input: the tip feeds the 1M beside it, then runs down the front to the series resistor.
        (tip, B, SIGNAL, [(4.8, 21.99), (7.1, 21.99)]),
        (tip, F, SIGNAL, [(4.8, 21.99), (3.1, 23.69), (3.1, 42.8)]),
        (tip, B, SIGNAL, [(3.1, 42.8), (3.54, 43.24), (3.54, 44.44)]),
        # Shared + input: stays under the op amp, the clamp and the series resistor.
        (n('BUF'), B, SIGNAL, [(11.95, 42.41), (11.95, 48.13)]),
        (n('BUF'), B, SIGNAL, [(10.65, 42.41), (10.65, U_Y)]),
        (n('BUF'), B, SIGNAL, [(11.95, U_Y), (4.35, U_Y), (3.54, 46.08)]),
        (n('PARK'), B, SIGNAL, [(9.35, 48.13), (9.35, 49.0), (10.0, 49.0), (10.0, 48.13)]),
        # OUT 1
        (n('FB1'), B, SIGNAL, [(10, 42.41), (10, 41.2), (9.4, 40.65), (9.4, 39.15)]),
        (n('DRV1'), B, SIGNAL, [(9.35, 42.41), (9.35, 41.65), (8.75, 41.45), (8.3, 41.2), (7.825, 40.65)]),
        (n('DRV1'), B, SIGNAL, [(7.825, 40.65), (6.9, 40.0), (6.9, 32.9), (6.34, 32.34), (R_X, 32.34)]),
        (n('OUT1'), B, RAIL, [(R_X, 35.26), (4.4, 35.26), (4.8, 35.67)]),
        (n('OUT1'), F, SIGNAL, [(4.8, 35.67), (5.77, 35.67), (7.775, 37.68)]),
        (n('OUT1'), B, SIGNAL, [(7.775, 37.68), (7.775, 39.15)]),
        # OUT 2
        (n('FB2'), B, SIGNAL, [(12.6, 42.41), (12.6, 41.2), (12.3, 40.65), (12.3, 39.15)]),
        (n('DRV2'), B, SIGNAL, [(13.25, 42.41), (13.25, 41.75), (13.875, 41.0), (13.875, 40.65)]),
        (n('DRV2'), B, SIGNAL, [(13.25, 42.41), (13.15, 43.75)]),
        (n('DRV2'), F, SIGNAL, [(13.15, 43.75), (1.9, 43.75)]),
        (n('DRV2'), B, SIGNAL, [(1.9, 43.75), (R_X, 44.15), (R_X, 46.04)]),
        (n('OUT2'), B, RAIL, [(R_X, 48.96), (4.4, 48.96), (4.8, 49.35)]),
        (n('OUT2'), F, SIGNAL, [(4.8, 49.35), (5.95, 48.2), (13.4, 48.2), (13.75, 47.85), (13.75, 37.7), (13.6, 37.7)]),
        (n('OUT2'), B, SIGNAL, [(13.6, 37.7), (13.925, 38.1), (13.925, 39.15)]),
        # OUT 3
        (n('FB3'), B, SIGNAL, [(12.6, 48.13), (12.6, 49.3), (12.3, 49.89), (12.3, 51.39)]),
        (n('DRV3'), B, SIGNAL, [(13.25, 48.13), (13.25, 48.8), (13.875, 49.5), (13.875, 49.89)]),
        (n('DRV3'), B, SIGNAL, [(13.25, 48.13), (13.15, 46.6)]),
        (n('DRV3'), F, SIGNAL, [(13.15, 46.6), (11.7, 46.6), (11.4, 46.3), (9.7, 46.3), (9.4, 46.6), (2.8, 46.6), (2.3, 47.1), (2.3, 57.7), (1.9, 58.1)]),
        (n('DRV3'), B, SIGNAL, [(1.9, 58.1), (R_X, 58.5), (R_X, 59.74)]),
        (n('OUT3'), B, RAIL, [(R_X, 62.66), (4.4, 62.66), (4.8, 63.03)]),
        (n('OUT3'), F, SIGNAL, [(4.8, 63.03), (13.6, 63.03), (14.1, 62.53), (14.1, 53.1), (13.925, 52.8)]),
        (n('OUT3'), B, SIGNAL, [(13.925, 52.8), (13.925, 51.39)]),
        # Rails: VCC enters at (8.4, 52), VEE at (7.4, 50.1).
        ('VCC', F, RAIL, [(8.4, 52.0), (8.4, 49.3)]),
        ('VCC', B, RAIL, [(8.4, 49.3), (8.4, 45.95)]),
        ('VCC', F, RAIL, [(8.4, 45.95), (8.4, 44.9), (8.8, 44.5), (11.3, 44.5)]),
        ('VCC', F, RAIL, [(8.8, 44.5), (6.65, 44.5)]),
        ('VCC', B, RAIL, [(6.65, 44.5), (6.5, 44.32), (5.26, 44.32)]),
        ('VCC', B, RAIL, [(11.3, 44.5), (11.3, 41.2), (10.85, 40.675)]),
        ('VEE', B, RAIL, [(7.4, 50.1), (10.3, 50.1), (10.85, 49.865)]),
        ('VEE', B, RAIL, [(10.85, 49.865), (11.3, 49.4), (11.3, 48.13)]),
        ('VEE', B, RAIL, [(7.4, 50.1), (6.9, 49.6), (6.9, 47.4), (5.72, 46.22), (5.26, 46.22)]),
        ('GND', B, 0.5, [(10.85, 39.125), (10.85, 37.7)]),
        ('GND', B, 0.5, [(10.85, 51.415), (10.85, 52.8)]),
        ('GND', B, SIGNAL, [(10.65, 48.13), (10.65, 46.95)]),
        # Ground past the output tracks: along the right edge, and from the op amp to the front below OUT 2.
        ('GND', F, RAIL, [(14.25, 36.5), (14.25, 50.6)]),
        ('GND', B, RAIL, [(7.6, 47.45), (7.6, 49.15)]),
    ]
    v = [(tip, 3.1, 42.8), (n('OUT1'), 7.775, 37.68), (n('DRV2'), 13.15, 43.75), (n('DRV2'), 1.9, 43.75),
         (n('OUT2'), 13.6, 37.7), (n('DRV3'), 13.15, 46.6), (n('DRV3'), 1.9, 58.1), (n('OUT3'), 13.925, 52.8),
         ('VCC', 8.4, 49.3), ('VCC', 8.4, 45.95), ('VCC', 11.3, 44.5), ('VCC', 6.65, 44.5), ('GND', 10.65, 46.95), ('GND', 7.6, 47.45), ('GND', 7.6, 49.15),
         ('GND', 10.85, 37.7), ('GND', 10.85, 52.8)]
    return t, v


def _shared_copper():
    """Power entry, the rails to both groups and the A to B switch contact link."""
    pos, neg, top, bottom = '/PWR/POS_RAW', '/PWR/NEG_RAW', HEADER_Y - 5.08, HEADER_Y + 5.08
    left, right = HEADER_X - 1.27, HEADER_X + 1.27
    d = GROUP_PITCH
    t = [
        (pos, B, POWER, [(left, top), (right, top), (12.6, 64.0), (12.6, 61.5)]),
        ('/PWR/POS_D', B, POWER, [(12.6, 57.5), (9.7, 57.46)]),
        (neg, B, POWER, [(left, bottom), (right, bottom), (12.6, 80.0), (12.6, 83.6)]),
        ('/PWR/NEG_D', B, POWER, [(12.6, 87.6), (9.7, 87.64)]),
        ('VCC', B, 0.5, [(9.7, 54.54), (8.1, 54.54), (8.1, 59.18), (9.7, 59.18)]),
        ('VEE', B, 0.5, [(9.7, 90.56), (8.1, 90.56), (8.1, 85.88), (9.7, 85.88)]),
        # To group A
        ('VCC', B, RAIL, [(8.1, 54.54), (8.1, 52.3), (8.4, 52.0)]),
        ('VEE', B, RAIL, [(8.1, 85.88), (8.1, 73.0), (1.3, 73.0)]),
        ('VEE', F, RAIL, [(7.4, 73.0), (7.4, 64.6)]),
        ('VEE', B, RAIL, [(7.4, 64.6), (7.4, 50.1)]),
        # To group B, along the left edge
        ('VCC', B, RAIL, [(8.1, 59.18), (8.1, 70.6), (7.7, 71.0), (0.85, 71.0)]),
        ('VCC', F, RAIL, [(0.85, 71.0), (0.66, 71.2), (0.66, 56.4 + d), (0.85, 56.6 + d)]),
        ('VCC', B, RAIL, [(0.85, 56.6 + d), (7.9, 56.6 + d), (8.4, 56.1 + d), (8.4, 52.0 + d)]),
        ('VEE', F, RAIL, [(1.3, 73.0), (1.22, 73.2), (1.22, 53.0 + d), (1.3, 53.1 + d)]),
        ('VEE', B, RAIL, [(1.3, 53.1 + d), (6.9, 53.1 + d), (7.4, 52.6 + d), (7.4, 50.1 + d)]),
        # Second ground path of group B, where group A has the IN_A track
        ('GND', B, SIGNAL, [(2.5, 41.0 + d), (2.5, 43.7 + d), (2.72, 44.2 + d), (2.72, 47.12 + d), (3.0, 47.4 + d)]),
        # An unpatched B follows A.
        ('/IN_A', B, SIGNAL, [(3.54, 44.44), (3.1, 44.0), (2.72, 44.38), (2.72, 47.12), (3.0, 47.4)]),
        ('/IN_A', F, SIGNAL, [(3.0, 47.4), (3.0, 66.61), (4.8, 68.41)]),
    ]
    v = [('VCC', 8.4, 52.0), ('VEE', 7.4, 73.0), ('VEE', 7.4, 64.6), ('VEE', 1.3, 73.0), ('VCC', 0.85, 71.0),
         ('VCC', 0.85, 56.6 + d), ('VCC', 8.4, 52.0 + d), ('VEE', 1.3, 53.1 + d), ('/IN_A', 3.0, 47.4), ('GND', 3.0, 47.4 + d)]
    return t, v


# Extra ground vias, (x, y).
STITCH = [
    (1.4, 10.2), (6.6, 10.2), (11.8, 10.2), (9.0, 14.6), (3.0, 15.0), (13.8, 16.2), (6.2, 19.0), (1.4, 20.6),
    (11.0, 20.6), (6.6, 24.2), (13.4, 25.0), (1.4, 25.8), (9.0, 28.6), (3.8, 30.2), (13.8, 30.2), (7.0, 31.8),
    (10.6, 31.8), (3.8, 33.8), (13.8, 33.8), (8.6, 35.0), (1.4, 36.6), (6.2, 39.8), (1.4, 41.8), (7.8, 43.0),
    (1.4, 50.2), (1.4, 55.4), (13.4, 55.4), (6.6, 55.8), (3.8, 60.2), (9.0, 63.8), (1.4, 64.6), (13.8, 65.4),
    (6.6, 69.0), (1.4, 69.8), (9.0, 73.4), (3.8, 74.2), (7.0, 78.2), (13.8, 78.6), (2.2, 79.8), (10.2, 79.8),
    (2.2, 83.4), (6.2, 83.4), (3.8, 87.8), (13.8, 89.4), (2.2, 92.6), (2.2, 96.2), (6.6, 96.6), (3.0, 105.8),
    (3.0, 112.2), (8.2, 112.2), (13.4, 112.2), (5.4, 115.0), (10.6, 116.6),
]


def positions() -> dict[str, tuple[float, float, float]]:
    out = dict(JACKS) | _POWER_PARTS
    for i in range(len(GROUPS)):
        out |= {ref: (_GROUP_PARTS[a][0], round(_GROUP_PARTS[a][1] + i * GROUP_PITCH, 4), _GROUP_PARTS[a][2])
                for a, ref in _references(i).items()}
    return out


def copper():
    """(tracks, vias) of the whole board."""
    tracks, vias = _shared_copper()
    for i, (name, tip) in enumerate((('A', '/IN_A'), ('B', '/B/IN_TIP'))):
        dy = i * GROUP_PITCH
        t, v = _group_copper(tip, name)
        tracks += [(net, layer, w, [(x, y + dy) for x, y in pts]) for net, layer, w, pts in t]
        vias += [(net, x, y + dy) for net, x, y in v]
    return tracks, vias + [('GND', x, y) for x, y in STITCH]


POUR_INSET = 0.4
