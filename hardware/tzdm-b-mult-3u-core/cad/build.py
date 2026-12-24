#!/usr/bin/env python3
"""Write every generated file of the 3U core board from layout.py (KiCad's python + trimesh).

    /usr/bin/python3 hardware/tzdm-b-mult-3u-core/cad/build.py [--renders DIR]

The assembly model of both boards belongs to the front board: ../../tzdm-b-mult-3u/cad/build.py. Run that one after this.
--renders also writes KiCad pictures to DIR. They are for looking at and are not committed.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

sys.dont_write_bytecode = True
CAD = Path(__file__).resolve().parent
sys.path[:0] = [str(CAD), str(CAD.parents[1] / 'shared/gen')]
import pcbnew  # noqa: E402

import board_tools as T  # noqa: E402
import exports as X  # noqa: E402
import layout as L  # noqa: E402

PCB = CAD / f'{L.VARIANT}.kicad_pcb'
LAYERS = {L.F: pcbnew.F_Cu, L.B: pcbnew.B_Cu}
NOTES = ('1. Surface-mount parts on the front (gap side). 2. Sockets on the front, header on the rear.',
         '3. Push onto the plugs of the front board, then two M3 x 6 screws from the rear.')


def draw_board():
    board = T.new_board(L.BOARD_T, L.VARIANT, L.REVISION)
    T.place_parts(board, L.VARIANT, L.positions())
    (x0, x1), (y0, y1) = L.BOARD_X, L.BOARD_Y
    T.outline(board, x0, y0, x1, y1)
    for ref, (x, y) in L.HOLES.items():
        T.npth(board, ref, x, y, L.SCREW_HOLE_D, 'M3 screw', library='')
        for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
            T.no_tracks(board, layer, x, y, L.SCREW_KEEPOUT_D)
    tracks, vias = L.copper()
    for net, layer, width, points in tracks:
        T.track(board, net, points, LAYERS[layer], width)
    for net, x, y in vias:
        T.via(board, net, x, y)
    T.gnd_pour(board, x0 + L.POUR_INSET, y0 + L.POUR_INSET, x1 - L.POUR_INSET, y1 - L.POUR_INSET)
    silk(board)
    return board


def silk(board):
    """Rear marks, to be read with the power cable in hand."""
    y = L.HEADER_Y
    T.text(board, '+12 V', L.JACK_X, y - 11.4)
    T.text(board, '-12 V', L.JACK_X, y + 11.4)
    T.text(board, 'RED STRIPE', L.JACK_X, y + 16.6)
    T.text(board, f'{L.VARIANT} {L.REVISION}', 7.9, 100.0, angle=90)
    T.text(board, 'UP', L.JACK_X, 13.6, size=1.2, thickness=0.18)
    for wing in (-0.7, 0.7):
        T.line(board, pcbnew.B_SilkS, (L.JACK_X, 10.6), (L.JACK_X + wing, 11.6))
    for x, y in L.HOLES.values():
        T.text(board, 'M3 x 6', x + 0.6, y - 4.2)


def write(board, path: Path = PCB) -> None:
    T.save(board, path)


def build() -> None:
    write(draw_board())


def export() -> None:
    drawings, fab = CAD / 'drawings', CAD / 'fab'
    drawings.mkdir(exist_ok=True)
    fab.mkdir(exist_ok=True)
    X.gerbers(PCB, fab / 'gerber')
    X.bom(PCB, fab / f'{L.VARIANT}-bom.csv')
    X.placement(PCB, fab / f'{L.VARIANT}-placement.csv')
    X.check_placement(PCB, fab / f'{L.VARIANT}-bom.csv', fab / f'{L.VARIANT}-placement.csv')
    X.assembly_drawing(PCB, drawings / f'{L.VARIANT}-assembly.svg', L.VARIANT,
                       sides=('Front (gap side, parts)', 'Rear (power header)'), notes_below=NOTES)
    X.layer_svg(PCB, drawings / 'board-front-copper.svg', 'F.Cu,Edge.Cuts')
    X.layer_svg(PCB, drawings / 'board-rear-copper.svg', 'B.Cu,Edge.Cuts', mirror=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--renders', type=Path)
    a = ap.parse_args()
    build()
    export()
    if a.renders:
        a.renders.mkdir(parents=True, exist_ok=True)
        for side, view in (('top', 'front'), ('bottom', 'rear')):
            X.render(PCB, a.renders / f'core-{view}.png', side, 600, 1800)


if __name__ == '__main__':
    main()
