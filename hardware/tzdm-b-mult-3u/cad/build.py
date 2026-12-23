#!/usr/bin/env python3
"""Write every generated 3U file from layout.py (KiCad's python + trimesh).

    /usr/bin/python3 hardware/tzdm-b-mult-3u/cad/build.py [--renders DIR]

--renders also writes KiCad pictures to DIR. They are for looking at and are not committed.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

sys.dont_write_bytecode = True
CAD = Path(__file__).resolve().parent
sys.path[:0] = [str(CAD), str(CAD.parents[1] / 'shared/gen')]
import pcbnew  # noqa: E402

import board_tools as T  # noqa: E402
import exports as X  # noqa: E402
import layout as L  # noqa: E402
import model_geometry as G  # noqa: E402

PCB, PANEL = CAD / f'{L.VARIANT}.kicad_pcb', CAD / f'{L.VARIANT}-panel.kicad_pcb'
LAYERS = {L.F: pcbnew.F_Cu, L.B: pcbnew.B_Cu}


def draw_board():
    board = T.new_board(L.BOARD_T, L.VARIANT, L.REVISION)
    T.place_parts(board, L.VARIANT, L.positions())
    (x0, x1), (y0, y1) = L.BOARD_X, L.BOARD_Y
    T.outline(board, x0, y0, x1, y1)
    tracks, vias = L.copper()
    for net, layer, width, points in tracks:
        T.track(board, net, points, LAYERS[layer], width)
    for net, x, y in vias:
        T.via(board, net, x, y)
    T.gnd_pour(board, x0 + L.POUR_INSET, y0 + L.POUR_INSET, x1 - L.POUR_INSET, y1 - L.POUR_INSET)
    silk(board)
    return board


def silk(board):
    """Rear marks. Each jack label stands beside its sleeve pad, on the board edge side."""
    for group, refs in L.GROUPS.items():
        for i, ref in enumerate(refs):
            T.text(board, f'{ref} {group} {f"OUT{i}" if i else "IN"}', 2.2, L.JACKS[ref][1] - 4.4, angle=90)
    T.text(board, f'{L.VARIANT} {L.REVISION}', 12.6, 23.0, size=1.2, thickness=0.18, angle=90)
    T.text(board, 'UP', 9.4, 12.6, size=1.2, thickness=0.18)
    for wing in (-0.7, 0.7):
        T.line(board, pcbnew.B_SilkS, (9.4, 10.2), (9.4 + wing, 11.2))
    T.text(board, '+12 V', L.HEADER_X, 64.4)
    T.text(board, '-12 V', L.HEADER_X, 79.6)
    T.text(board, 'RED STRIPE', 10.15, 80.95)
    T.text(board, '1', 8.4, L.HEADER_Y + 5.08)


def draw_panel():
    panel = T.new_board(L.PANEL_T, f'{L.VARIANT} panel', L.REVISION)
    T.outline(panel, 0, 0, L.PANEL_W, L.PANEL_H)
    for ref, (x, y, _) in L.JACKS.items():
        T.npth(panel, f'B{ref[1:]}', x, y, L.JACK_BORE_D, ref)
    for ref, (x, y) in L.FIX.items():
        T.npth(panel, ref, x, y, L.FIX_D, 'M3')
    return panel


def write(board, path: Path = PCB) -> None:
    board.BuildConnectivity()  # without it the zone filler finds no ground items and removes the whole pour
    T.save(board, path, T.INTERLOCKED_JACKS)


def annotate(svg: Path) -> None:
    """Group brackets between the views and this board's own assembly order (margins 6 and 12 of the shared drawing)."""
    x, items = 6 + L.BOARD_W + 1.5, []
    for group, refs in L.GROUPS.items():
        a, b = (12 + L.JACKS[r][1] - L.BOARD_Y[0] for r in (refs[0], refs[-1]))
        a, b = a - 5, b + 5
        items += [f'<path d="M{x:.2f} {a:.2f}h1.5v{b - a:.2f}h-1.5" style="fill:none;stroke:#111;stroke-width:.25"/>',
                  f'<text x="{x + 2.6:.2f}" y="{(a + b) / 2:.2f}" style="font-weight:bold">Group {group}</text>',
                  f'<text x="{x + 2.6:.2f}" y="{(a + b) / 2 + 2.6:.2f}">{refs[0]} IN</text>',
                  f'<text x="{x + 2.6:.2f}" y="{(a + b) / 2 + 5.2:.2f}">{refs[1]}-{refs[-1]} OUT</text>']
    text = svg.read_text()
    old = re.search(r'<text x="6" y="([\d.]+)" class="note">The rear surface-mount parts come first[^<]*</text>', text)
    order = ('1. Rear surface-mount parts. 2. Header on the rear, soldered from the front.', '3. Jacks and panel; tighten the nuts, then solder the jacks from the rear.')
    notes = '\n'.join(f'<text x="6" y="{float(old[1]) + 2.4 * i:g}" class="note">{t}</text>' for i, t in enumerate(order))
    svg.write_text(text.replace(old[0], notes).replace('\n</svg>', '\n' + '\n'.join(items) + '\n</svg>'))


def build() -> None:
    write(draw_board())
    T.panel_project(PANEL.with_suffix('.kicad_pro'))
    T.save(draw_panel(), PANEL, None)


def export() -> None:
    drawings, fab = CAD / 'drawings', CAD / 'fab'
    drawings.mkdir(exist_ok=True)
    fab.mkdir(exist_ok=True)
    X.gerbers(PCB, fab / 'gerber')
    X.gerbers(PANEL, fab / 'panel-gerber')
    X.bom(PCB, fab / f'{L.VARIANT}-bom.csv')
    X.placement(PCB, fab / f'{L.VARIANT}-placement.csv')
    assembly = drawings / f'{L.VARIANT}-assembly.svg'
    X.assembly_drawing(PCB, assembly, L.VARIANT)
    annotate(assembly)
    X.layer_svg(PCB, drawings / 'board-front-copper.svg', 'F.Cu,Edge.Cuts')
    X.layer_svg(PCB, drawings / 'board-rear-copper.svg', 'B.Cu,Edge.Cuts', mirror=True)
    X.layer_svg(PANEL, drawings / 'panel-front.svg', 'F.Cu,F.Mask,Edge.Cuts')
    G.write_glb(PCB, PANEL, CAD / f'assembly/{L.VARIANT}-assembly.glb', X.parts(PCB), L.BOARD_T, L.PANEL_T)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--renders', type=Path)
    a = ap.parse_args()
    build()
    export()
    if a.renders:
        a.renders.mkdir(parents=True, exist_ok=True)
        for pcb, name in ((PCB, 'board'), (PANEL, 'panel')):
            for side, view in (('top', 'front'), ('bottom', 'rear')):
                X.render(pcb, a.renders / f'{name}-{view}.png', side, 600, 1800)


if __name__ == '__main__':
    main()
