# tzdm-b-mult-3u

Buffered multiple for Eurorack 3U, 3HP: 2 groups of 1 input and 3 outputs. Group A: J1 is the input, J2 to J4 are the outputs. Group B: J5 is the input, J6 to J8 are the outputs. With nothing in J5, group B copies the signal of J1. Digital work on physical hold.

- `cad/layout.py` is the only source of the board and panel geometry, including every track and via. After a change, run `/usr/bin/python3 cad/build.py` (KiCad 10.0.9, trimesh) and `python3 cad/width_study.py`, then commit every file they write. `--renders DIR` also writes pictures to look at.
- `cad/panel.py` holds the names on the panel and the signal path of its lines. Positions come from `layout.py`, the look from `hardware/shared/panel/`.
- `cad/tzdm-b-mult-3u.kicad_sch` and `.kicad_pro` come from `hardware/shared/gen/`.
- `cad/fab/` holds Gerbers, drill files, the parts list and the placement file for review only. `cad/assembly/` holds the 3D model.
- `test/check.sh` (needs KiCad) covers the rebuild, design rules, nets and copper isolation. `test/offline.sh` (Python standard library) covers the mechanical fit and the placement limits. Both include failing mutations. `python3 test/fit.py --report` prints every value.

See the [3U page](../../doc/src/content/docs/project/tzdm-b-mult-3u/index.mdx) for results and holds, and [shared hardware](../shared/README.md) for the board tools.
