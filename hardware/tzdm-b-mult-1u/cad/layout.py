"""Single geometry source of the tzdm-b-mult-1u board and panel (standard library only).

Front view in millimetres: origin at the panel's top-left corner, X right, Y down. Rotations are KiCad's. The jacks sit
on the front; every other part sits on the rear, where KiCad mirrors the local Y before it turns the part.
"""
VARIANT = 'tzdm-b-mult-1u'
REVISION = '0.1'

# Intellijel 1U technical specifications (as read for tzdm-ao): 39.65 face, dia 3.2 fixing holes 3.0 from the top and
# bottom edges, the first 7.5 from the left edge, 22.5 between the rail lips.
PANEL_H = 39.65
RAIL_OPENING = 22.5
FIX_D = 3.2
FIX_Y = (3.0, PANEL_H - 3.0)
FIX_X0, HP = 7.5, 5.08
PANEL_W = 30.00           # 6HP in Doepfer's width table
SLOT_W = 6 * HP
FIX = tuple((x, y) for y in FIX_Y for x in (FIX_X0, FIX_X0 + 3 * HP))

BOARD_W, BOARD_H = 29.80, 21.60
BOARD_X = (PANEL_W - BOARD_W) / 2
BOARD_Y = (PANEL_H - BOARD_H) / 2
BOARD = (BOARD_X, BOARD_Y, BOARD_X + BOARD_W, BOARD_Y + BOARD_H)

# The jack block of tzdm-p-mult-1u, at the left edge: two facing columns, sleeve terminals inward. The right column
# sits STAGGER lower so that the sleeve pads interleave.
COLUMN = 12.20
PITCH = 10.00
STAGGER = 2.10
_X = (6.40, 6.40 + COLUMN)
_Y = (PANEL_H - PITCH - STAGGER) / 2
JACKS = {
    'J1': (_X[0], _Y, 270.0),
    'J2': (_X[1], _Y + STAGGER, 90.0),
    'J3': (_X[0], _Y + PITCH, 270.0),
    'J4': (_X[1], _Y + PITCH + STAGGER, 90.0),
}
JACK_BORE_D = 6.6         # thread dia 6 +/-0.15, as on tzdm-ao

# Header strip between the right jack bodies (X 24.60) and the board edge (X 29.90). Pin 1 is the lower left pin, so
# that -12 V is at the bottom.
HEADER_CX, HEADER_CY = 27.00, PANEL_H / 2
_U = (12.50, PANEL_H / 2)
PARTS = {
    **JACKS,
    'P1': (HEADER_CX - 1.27, HEADER_CY + 5.08, 0.0),
    'U1': (*_U, 0.0),
    # power entry: +12 V along the top edge, -12 V along the bottom edge
    'D1': (20.30, 11.10, 0.0),
    'F1': (14.20, 10.50, 180.0),
    'C1': (9.50, 10.50, 180.0),
    'D2': (17.00, 28.72, 180.0),
    'F2': (10.90, 29.20, 180.0),
    'C2': (6.20, 29.20, 0.0),
    # input
    'R1': (4.30, 11.90, 0.0),
    'R2': (4.30, 13.775, 0.0),
    'D3': (3.04, 20.60, 0.0),
    # outputs 1 (J2) and 2 (J3) use the op amp pins on the left
    'C4': (6.45, 16.25, 180.0),
    'R7': (6.45, 17.95, 0.0),
    'C6': (6.45, 19.825, 180.0),
    'R6': (6.45, 21.55, 180.0),
    'C3': (6.45, 23.05, 180.0),
    'R3': (19.60, 14.00, 0.0),
    'R4': (5.20, 25.10, 180.0),
    # output 3 (J4) uses the pins on the right
    'C5': (18.00, 16.45, 0.0),
    'R8': (18.00, 18.20, 180.0),
    'C7': (18.00, 20.40, 180.0),
    'R5': (19.60, 24.60, 0.0),
}

# Copper, routed by hand: (net, layer, width, points). Each feedback track (OUT, SIGNAL width) starts at
# the jack tip pad itself, apart from the track that carries the output current.
SIGNAL, RAIL, RAW = 0.25, 0.40, 0.60
_T = {r: (x + (-4.92 if rot == 270 else 4.92), y) for r, (x, y, rot) in JACKS.items()}
_RAW_X = (PARTS['P1'][0], PARTS['P1'][0] + 2.54)
_Y12P, _Y12N = PARTS['P1'][1] - 10.16, PARTS['P1'][1]
TRACKS = [
    # power entry
    ('/PWR/POS_RAW', 'B', RAW, [(_RAW_X[1], _Y12P), (_RAW_X[0], _Y12P), (22.085, 11.10)]),
    ('/PWR/POS_D', 'B', RAW, [(18.30, 11.10), (16.60, 11.10), (15.66, 10.50)]),
    ('/PWR/NEG_RAW', 'B', RAW, [(_RAW_X[1], _Y12N), (_RAW_X[0], _Y12N), (_RAW_X[0], 26.60), (23.61, 28.72), (19.00, 28.72)]),
    ('/PWR/NEG_D', 'B', RAW, [(15.00, 28.72), (13.80, 28.72), (12.36, 29.20)]),
    ('VCC', 'B', RAIL, [(12.74, 10.50), (10.975, 10.50), (10.975, 12.20)]),
    ('VCC', 'F', 0.30, [(10.975, 12.20), (11.38, 12.605), (11.38, 14.21), (8.25, 17.34), (8.25, 19.95)]),
    ('VCC', 'B', RAIL, [(7.225, 19.95), (8.25, 19.95)]),
    ('VCC', 'B', SIGNAL, [(8.25, 19.95), (8.80, 19.825), (9.64, 19.825)]),
    ('VCC', 'F', RAIL, [(10.975, 12.20), (4.10, 12.20), (3.20, 13.10), (3.20, 18.45), (2.90, 18.75)]),
    ('VCC', 'B', RAIL, [(2.90, 18.75), (2.10, 19.55)]),
    ('VEE', 'B', RAIL, [(9.44, 29.20), (7.675, 29.20)]),
    ('VEE', 'B', RAIL, [(8.55, 29.20), (8.55, 27.60)]),
    ('VEE', 'F', RAIL, [(8.55, 27.60), (16.90, 27.60)]),
    ('VEE', 'B', RAIL, [(16.90, 27.60), (16.90, 20.60), (17.225, 20.40)]),
    ('VEE', 'B', SIGNAL, [(15.36, 19.825), (16.40, 19.825), (17.00, 20.40)]),
    ('VEE', 'F', RAIL, [(8.55, 27.60), (4.40, 27.60), (3.60, 26.80), (3.60, 22.90)]),
    ('VEE', 'B', RAIL, [(3.60, 22.90), (2.25, 21.55)]),
    # input
    ('/A/IN_TIP', 'B', SIGNAL, [_T['J1'], (3.475, 13.775)]),
    ('/A/IN_TIP', 'B', SIGNAL, [_T['J1'], (3.355, 11.90)]),
    ('/A/BUF', 'B', SIGNAL, [(5.125, 13.775), (4.10, 14.80), (4.10, 20.60)]),
    ('/A/BUF', 'B', SIGNAL, [(4.10, 18.90), (8.20, 18.90), (8.475, 19.175), (15.36, 19.175)]),
    ('/A/BUF', 'B', SIGNAL, [(9.64, 20.475), (10.55, 20.475), (10.90, 20.125), (10.90, 19.175)]),
    ('/A/PARK', 'B', SIGNAL, [(15.36, 21.125), (15.36, 21.775)]),
    # output 1: op amp pins 1 and 2, feedback from the J2 tip pad
    ('/A/FB1', 'B', SIGNAL, [(9.64, 21.125), (8.75, 21.125), (8.315, 20.69), (6.10, 20.69), (5.625, 21.165), (5.625, 23.05)]),
    ('/A/DRV1', 'B', SIGNAL, [(9.64, 21.775), (8.85, 21.775), (8.85, 22.05), (7.85, 23.05), (7.225, 23.05)]),
    ('/A/DRV1', 'B', SIGNAL, [(9.64, 21.775), (11.00, 21.775), (12.30, 20.475)]),
    ('/A/DRV1', 'F', SIGNAL, [(12.30, 20.475), (16.00, 20.475), (16.75, 19.725), (16.75, 13.80)]),
    ('/A/DRV1', 'B', SIGNAL, [(16.75, 13.80), (16.95, 14.00), (18.14, 14.00)]),
    ('/A/OUT1', 'B', SIGNAL, [(7.275, 21.55), (8.29, 21.55)]),
    ('/A/OUT1', 'F', SIGNAL, [(8.29, 21.55), (19.45, 21.55), (23.52, 17.48), _T['J2']]),
    ('/A/OUT1', 'B', RAIL, [(21.06, 14.00), (21.645, 14.00), _T['J2']]),
    # output 2: pins 7 and 6, feedback from the J3 tip pad
    ('/A/DRV2', 'B', SIGNAL, [(9.64, 17.875), (8.85, 17.875), (7.225, 16.25)]),
    ('/A/DRV2', 'B', SIGNAL, [(7.225, 16.25), (6.90, 15.925), (6.90, 15.10)]),
    ('/A/DRV2', 'F', SIGNAL, [(6.90, 15.10), (6.45, 15.55), (6.45, 23.65), (7.90, 25.10)]),
    ('/A/DRV2', 'B', SIGNAL, [(7.90, 25.10), (6.66, 25.10)]),
    ('/A/FB2', 'B', SIGNAL, [(9.64, 18.525), (8.65, 18.525), (8.075, 17.95), (7.275, 17.95), (7.275, 17.475), (6.90, 17.10), (6.20, 17.10), (5.675, 16.575), (5.675, 16.25)]),
    ('/A/OUT2', 'B', SIGNAL, [(5.625, 17.95), (4.85, 17.95)]),
    ('/A/OUT2', 'F', SIGNAL, [(4.85, 17.95), (3.90, 18.90), (3.90, 21.355), _T['J3']]),
    ('/A/OUT2', 'B', RAIL, [(3.74, 25.10), (2.805, 25.10), _T['J3']]),
    # output 3: pins 8 and 9, feedback from the J4 tip pad
    ('/A/DRV3', 'B', SIGNAL, [(15.36, 17.875), (16.10, 17.875), (17.225, 16.75), (17.225, 16.125), (17.90, 15.45)]),
    ('/A/DRV3', 'F', SIGNAL, [(17.90, 15.45), (19.50, 15.45), (20.20, 16.15), (20.20, 19.30)]),
    ('/A/DRV3', 'B', SIGNAL, [(20.20, 19.30), (20.20, 22.00), (18.14, 24.06), (18.14, 24.60)]),
    ('/A/FB3', 'B', SIGNAL, [(15.36, 18.525), (16.30, 18.525), (16.625, 18.20), (17.175, 18.20), (17.175, 17.625), (17.475, 17.325), (18.25, 17.325), (18.775, 16.80), (18.775, 16.45)]),
    ('/A/OUT3', 'B', SIGNAL, [(18.825, 18.20), (21.90, 18.20), (23.00, 19.30), (23.00, 25.355), _T['J4']]),
    ('/A/OUT3', 'B', RAIL, [(21.06, 24.60), (22.245, 24.60), _T['J4']]),
    # short ground links beside the pour's thermal spokes
    ('GND', 'B', SIGNAL, [(5.675, 19.825), (4.90, 19.70)]),
    ('GND', 'B', SIGNAL, [(15.36, 20.475), (14.475, 20.475), (13.80, 19.80)]),
]
VIAS = [
    ('VCC', 10.975, 12.20), ('VCC', 8.25, 19.95), ('VCC', 2.90, 18.75),
    ('VEE', 8.55, 27.60), ('VEE', 16.90, 27.60), ('VEE', 3.60, 22.90),
    ('/A/DRV1', 12.30, 20.475), ('/A/DRV1', 16.75, 13.80), ('/A/OUT1', 8.29, 21.55),
    ('/A/DRV2', 6.90, 15.10), ('/A/DRV2', 7.90, 25.10), ('/A/OUT2', 4.85, 17.95),
    ('/A/DRV3', 17.90, 15.45), ('/A/DRV3', 20.20, 19.30),
]
GND_VIAS = [
    (4.90, 19.70), (13.80, 19.80), (1.00, 11.95), (1.00, 16.45), (1.00, 26.95), (6.30, 11.35),
    (6.20, 10.15), (12.10, 12.25), (14.40, 12.95), (13.70, 16.95), (9.00, 15.45), (11.00, 22.55),
    (14.30, 24.45), (3.20, 29.15), (10.70, 26.65), (13.70, 26.65), (17.80, 26.25), (21.00, 21.45),
    (21.80, 16.65), (24.00, 19.95), (24.30, 9.95), (29.00, 9.95), (29.00, 29.65), (25.10, 28.55),
    (21.50, 27.45), (19.20, 19.35), (18.90, 22.25), (22.30, 13.15), (29.00, 21.05), (16.40, 12.85),
    (5.20, 14.95), (8.10, 26.75),
]
POUR_INSET = 0.5

# Rear silkscreen: (text, x, y, angle)
SILK = [
    (VARIANT[:-3], 7.40, 27.54, 0), (f'{VARIANT[-2:]} r{REVISION}', 3.80, 10.10, 0),
    ('IN', 1.55, 15.95, 0), ('OUT1', 22.20, 17.95, 0), ('OUT2', 1.15, 27.00, 90), ('OUT3', 22.60, 27.65, 0),
    ('+12 V', 27.00, 10.40, 0), ('1', 23.70, 23.60, 0), ('-12 V', 27.40, 28.58, 0), ('RED STRIPE', 25.10, 29.90, 0),
]
# The fab house clips silkscreen at solder mask openings. Only these two library outlines touch one: U1's pin 1 mark
# at the J3 switch pad, and the header outline at the J2 and J4 tip pads.
RULES = ''.join(
    f'(rule "library outline of {ref} clipped at a jack pad" (condition "A.memberOfFootprint(\'{ref}\') || B.memberOfFootprint(\'{ref}\')")'
    ' (constraint silk_clearance) (severity ignore))\n' for ref in ('U1', 'P1'))
# The jacks sit closer than their courtyards on purpose; test/check_fit.py checks their bodies, pads and terminals.
RULES += ('(rule "jack courtyards: replaced by the body and terminal clearance check" (condition "A.Reference == \'J*\' || B.Reference == \'J*\'")'
          ' (constraint courtyard_clearance) (severity ignore))\n')

BOARD_T = 1.6
PANEL_T = 1.6             # the modelled panel; the 2.0 aluminium option is reported by test/check_fit.py
