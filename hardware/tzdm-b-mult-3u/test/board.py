#!/usr/bin/env python3
"""Checks of the 3U front board and panel with KiCad.

    /usr/bin/python3 hardware/tzdm-b-mult-3u/test/board.py
"""
from __future__ import annotations

from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'shared/test'))
import board_check as C  # noqa: E402


def faults(B) -> dict:
    T, L = B.T, B.L
    front = B.LAYERS[L.F]
    tip, switch = (lambda ref, dy=dy: L.JACKS[ref][1] + dy for dy in (L.TIP, L.SWITCH))

    def bridge(pcb):  # drawn on net A, so only its copper tells
        T.track(pcb, '/FRONT/OUT_A3', [(L.JACK_X, tip('J4')), (3.0, tip('J4') + 1.5), (3.0, tip('J5') - 1.5), (L.JACK_X, tip('J5'))], front)

    def open_switch(pcb):
        T.track(pcb, '/FRONT/OUT_A1', [(L.JACK_X, switch('J2')), (2.0, switch('J2') + 3), (2.0, tip('J2') - 3), (L.JACK_X, tip('J2'))], front)

    return {'a bridge from OUT 3 of group A to IN of group B': (bridge, '/FRONT/OUT_A3'),
            'an output without its plug pin': (C.cut('/FRONT/OUT_B1'), '/FRONT/OUT_B1'),
            'missing ground copper': (C.no_ground, 'ground pour on F.Cu'), 'a connected switch pad': (open_switch, 'J2.TN'),
            'a missing A to B switch link': (C.cut('/FRONT/IN_A', lambda t: t.GetLayer() == front), '/FRONT/IN_A')}


if __name__ == '__main__':
    raise SystemExit(C.run('tzdm-b-mult-3u', (0.5, 0.5), faults))
