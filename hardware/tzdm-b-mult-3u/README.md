# tzdm-b-mult-3u

Buffered multiple for Eurorack 3U, 2HP: 2 groups of 1 input and 3 outputs, on two boards. This folder has the front board with the jacks, the panel and the stack of both boards. The circuit is on [tzdm-b-mult-3u-core](../tzdm-b-mult-3u-core/README.md). Group A: J1 is the input, J2 to J4 are the outputs. Group B: J5 is the input, J6 to J8 are the outputs. With nothing in J5, group B copies the signal of J1. Digital work on physical hold.

- `../shared/gen/stack.py` holds what both boards share: outline, jack column, connectors, spacers and the gap of 12 mm. After a change, build both boards.
- `cad/layout.py` is the only source of the front board and panel geometry, including every track and via. After a change, run `/usr/bin/python3 cad/build.py` (KiCad 10.0.9, trimesh), then commit every file it writes. `--renders DIR` also writes pictures to look at.
- The 3D model shows both boards, so build the core board first.
- `cad/panel.py` holds the names on the panel and the signal path of its lines. Positions come from `layout.py`, the look from `hardware/shared/panel/`.
- `cad/tzdm-b-mult-3u.kicad_sch` and `.kicad_pro` come from `hardware/shared/gen/`.
- `cad/fab/` holds Gerbers, drill files, the parts list and the placement file for review only. `cad/assembly/` holds the 3D model of the stack.
- `test/check.sh` (needs KiCad) covers the rebuild, design rules, nets and copper isolation. `test/offline.sh` (Python standard library) covers the mechanical fit of both boards and the placement limits. Both include failing mutations. `python3 test/fit.py --report` prints every value.

See the [3U page](../../doc/src/content/docs/project/tzdm-b-mult-3u/index.mdx) for results and holds, and [shared hardware](../shared/README.md) for the board tools.
