# tzdm-b-mult

**Look at [tzdm-central](https://github.com/Takazudo/tzdm-central#readme) first.** It has the index of all tzdm modules, the shared parts and circuits, the common dimensions and rules, and the combined holds. This repository holds only what belongs to tzdm-b-mult.

Buffered multiple for Takazudo Modular (tzdm), in two variants:

| Variant | Format | Function |
| --- | --- | --- |
| [`tzdm-b-mult-1u`](hardware/tzdm-b-mult-1u/README.md) | Intellijel 1U, 6HP | One input, three buffered outputs |
| [`tzdm-b-mult-3u`](hardware/tzdm-b-mult-3u/README.md) | Eurorack 3U, 3HP | Two such groups. With nothing in IN B, group B copies IN A |

The digital design of both variants is complete: circuit, simulation, boards, panels and 3D models. It is on physical hold. Nothing is ordered, built or measured.

- [Documentation site with 3D viewers](https://tzdm-b-mult.zudolab.dev/) ([source](doc/src/content/docs/project/index.mdx), [deployment](circuit/WORKFLOW.md#deployment))
- [Shared hardware and tools](hardware/shared/README.md)
- [Workflow](circuit/WORKFLOW.md)

```sh
pnpm install
pnpm dev                       # documentation site
bash verification/validate.sh  # offline checks
bash verification/kicad.sh     # KiCad 10.0.9 checks
python3 hardware/shared/sim/run.py  # simulation: ngspice 42, downloads the TI model
node verification/browser.mjs  # 3D viewers and page screenshots, after pnpm build; needs Playwright
```
