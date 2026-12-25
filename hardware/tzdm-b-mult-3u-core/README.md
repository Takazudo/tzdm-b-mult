# tzdm-b-mult-3u-core

Core board of the 2HP buffered multiple [tzdm-b-mult-3u](../tzdm-b-mult-3u/README.md). It carries both amplifier groups, the power entry with a shrouded header, and four sockets that meet the plugs of the front board. Digital work on physical hold.

- `cad/layout.py` is the only source of its placement, tracks and vias. The outline and the positions of sockets and screw holes come from `../shared/gen/stack.py`, which the front board uses too.
- After a change, run `/usr/bin/python3 cad/build.py`, then the build of the front board, because its 3D model shows both. Commit every file they write.
- `test/check.sh` (needs KiCad) covers the rebuild, design rules, nets and copper isolation, with failing mutations. The fit of the stack is checked by `../tzdm-b-mult-3u/test/offline.sh`.
