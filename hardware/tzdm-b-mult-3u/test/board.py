#!/usr/bin/env python3
"""3U board checks with KiCad: rebuild, design rules, nets, copper isolation and failing mutations.

    /usr/bin/python3 hardware/tzdm-b-mult-3u/test/board.py
"""
from __future__ import annotations

import filecmp
from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[3]
VARIANT = 'tzdm-b-mult-3u'
SOURCES = {'layout.py', 'panel.py', 'build.py', 'width_study.py', 'width-study.md', 'fp-lib-table', 'sym-lib-table',
           f'{VARIANT}.kicad_pro', f'{VARIANT}.kicad_sch'}


def tree(cad: Path) -> set[str]:
    return {f.relative_to(cad).as_posix() for f in cad.rglob('*') if f.is_file() and f.suffix not in ('.pyc', '.kicad_prl', '.lck')}


def main() -> int:
    committed = REPO / 'hardware' / VARIANT / 'cad'
    with tempfile.TemporaryDirectory() as d:
        shutil.copytree(REPO / 'hardware', Path(d) / 'hardware')
        cad = Path(d) / 'hardware' / VARIANT / 'cad'
        for name in tree(cad) - SOURCES:
            (cad / name).unlink()
        sys.path[:0] = [str(cad), str(cad.parent / 'test')]
        import build as B
        import copper
        T, L = B.T, B.L

        B.build()
        B.export()
        if tree(cad) != tree(committed):
            raise SystemExit(f'FAIL generated files differ: {sorted(tree(cad) ^ tree(committed))}')
        _, changed, errors = filecmp.cmpfiles(cad, committed, sorted(tree(cad)), shallow=False)
        if changed or errors:
            raise SystemExit(f'FAIL rebuild differs from the committed files: {changed + errors}')
        print(f'PASS rebuild: {len(tree(cad) - SOURCES)} generated files are identical, with the assembly model and part lists')

        assert {g: list(r) for g, r in L.GROUPS.items()} == T.spec.groups(VARIANT), 'layout groups differ from the specification'
        import verify
        nets = T.spec.nets(VARIANT)
        findings = (T.drc(B.PCB) + T.drc(B.PANEL, parity=False) + verify.check_nets(VARIANT, T.pad_nets(B.PCB))
                    + copper.check(B.PCB, nets))
        if findings:
            raise SystemExit('FAIL\n  ' + '\n  '.join(findings))
        print('PASS design rules with schematic parity: 0 violations, 0 unconnected; pad nets pass the circuit rules')
        print(f'PASS copper traced without net names: {len(set(nets.values()) - {None})} separate nets, every open pin alone, ground poured on both sides')

        front, rear = B.LAYERS[L.F], B.LAYERS[L.B]
        tip = lambda ref: L.JACKS[ref][1] + B.G.pads()['T']['at'][1]
        switch = lambda ref: L.JACKS[ref][1] + B.G.pads()['TN']['at'][1]

        def bridge(pcb):  # drawn on net A, so only its copper tells
            T.track(pcb, '/A/OUT3', [(L.JACK_X, tip('J4')), (3.6, tip('J4') + 1.0), (3.6, tip('J5') - 1.0), (L.JACK_X, tip('J5'))], front)

        def cut(pcb):
            for t in list(pcb.GetTracks()):
                if t.GetNetname() == '/B/BUF' and t.GetLayer() == rear and t.GetLength() > T.mm(6):
                    pcb.Delete(t)

        def no_ground(pcb):
            for z in list(pcb.Zones()):
                pcb.Delete(z)

        def open_switch(pcb):
            T.track(pcb, '/A/OUT1', [(L.JACK_X, switch('J2')), (3.0, switch('J2') + 2), (3.0, tip('J2') - 1), (L.JACK_X, tip('J2'))], rear)

        def no_link(pcb):
            for t in list(pcb.GetTracks()):
                if t.GetNetname() == '/IN_A' and t.GetStart().y > T.at(0, 47)[1]:
                    pcb.Delete(t)

        faults = {'a bridge from OUT 3 of group A to IN of group B': (bridge, '/A/OUT3'), 'a cut amplifier input': (cut, '/B/BUF'),
                  'missing ground copper': (no_ground, 'ground pour on F.Cu'), 'a connected switch pad': (open_switch, 'J2.TN'),
                  'a missing A to B switch link': (no_link, '/IN_A')}
        for label, (change, want) in faults.items():
            pcb = B.draw_board()
            change(pcb)
            B.write(pcb)
            seen, rules = [f for f in copper.check(B.PCB, nets) if want in f], T.drc(B.PCB)
            if not seen or not rules:
                raise SystemExit(f'FAIL accepts {label}: copper {seen}, design rules {rules}')
            print(f'PASS rejects {label}: {seen[0]}; design rules report {len(rules)}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
