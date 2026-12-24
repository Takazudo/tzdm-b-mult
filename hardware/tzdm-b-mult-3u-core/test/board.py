#!/usr/bin/env python3
"""Checks of the 3U core board with KiCad.

    /usr/bin/python3 hardware/tzdm-b-mult-3u-core/test/board.py
"""
from __future__ import annotations

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'shared/test'))
import board_check as C  # noqa: E402


def faults(B) -> dict:
    T, L = B.T, B.L

    def bridge(pcb):  # the two signal pins of one socket, drawn on one net
        x, y, _ = L.CONNECTORS['P2']
        T.track(pcb, '/OUT_A2', [(x, y), (x + 2.54, y)], B.LAYERS[L.B])

    return {'two outputs joined at a socket': (bridge, '/OUT_A2'), 'a cut amplifier input': (C.cut('/B/BUF'), '/B/BUF'),
            'a cut rail between the groups': (C.cut('VCC', lambda t: t.GetLength() > T.mm(10)), 'VCC'),
            'missing ground copper': (C.no_ground, 'ground pour on F.Cu')}


if __name__ == '__main__':
    raise SystemExit(C.run('tzdm-b-mult-3u-core', (0.35, 0.6), faults))     # all parts stand on the front, so the rear carries the ground
