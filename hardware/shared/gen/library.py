#!/usr/bin/env python3
"""Project symbol, footprint and 3D model library.

    python3 library.py --ao PATH   # rebuild from a tzdm-ao checkout at AO_COMMIT
    python3 library.py --check     # offline: committed files match the receipt and the generated files
    python3 library.py --check --ao PATH   # also rebuild from the checkout and compare

Symbols, footprints and package models are copies of the tzdm-ao ones with only the library name changed: pads and
drills are untouched. The fuse symbol is drawn here, and the jack model comes from model_geometry.py.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spec  # noqa: E402
from core import block  # noqa: E402

LIBDIR = HERE.parent / 'lib'
AO_COMMIT = 'ba6106f16a77505a587bb8daa672a2745f8407d5'
AO_LIB = 'hardware/shared/lib/tzdm-ao'
SYM = f'{spec.LIB}.kicad_sym'
WRL = f'{spec.LIB}.3dshapes/{spec.JACK_FP}.wrl'
RECEIPT = 'library-receipts.json'
SYMBOLS = ('WQP518MA', 'OPA4197IPWR', 'BAV199-7-F', 'D_Schottky', 'Conn_02x05_Odd_Even', 'R', 'C', 'PWR_FLAG')
FOOTPRINTS = sorted({p.footprint.split(':')[1] for s in spec.SHEETS for p in s.parts if p.footprint})
WRLS = ('IC_SOT-23', 'IC_TSSOP-14_4.4x5.0')
# KiCad 10.0.9 package models as merged meshes for the 3D views; the jack and the header are drawn by model_geometry.py.
MESHES = [f for f in FOOTPRINTS if f not in (spec.JACK_FP, spec.HEADER_FP)]
MESH_LICENCE = 'KiCad libraries licence: https://www.kicad.org/libraries/license/'

_FONT = '(effects (font (size 1.27 1.27)){})'
POLYFUSE = f"""(symbol "Polyfuse"
    (pin_numbers (hide yes))
    (pin_names (offset 0) (hide yes))
    (exclude_from_sim no) (in_bom yes) (on_board yes)
    (property "Reference" "F" (at 2.54 1.27 0) {_FONT.format(' (justify left)')})
    (property "Value" "Polyfuse" (at 2.54 -1.27 0) {_FONT.format(' (justify left)')})
    (property "Footprint" "" (at 0 0 0) {_FONT.format(' (hide yes)')})
    (property "Datasheet" "" (at 0 0 0) {_FONT.format(' (hide yes)')})
    (property "Description" "Resettable fuse, polymeric positive temperature coefficient" (at 0 0 0) {_FONT.format(' (hide yes)')})
    (symbol "Polyfuse_0_1"
      (rectangle (start -0.762 2.54) (end 0.762 -2.54) (stroke (width 0.254) (type default)) (fill (type none)))
      (polyline (pts (xy 0 2.54) (xy 0 -2.54)) (stroke (width 0) (type default)) (fill (type none)))
      (polyline (pts (xy -1.524 2.54) (xy -1.524 1.524) (xy 1.524 -1.524) (xy 1.524 -2.54)) (stroke (width 0) (type default)) (fill (type none)))
    )
    (symbol "Polyfuse_1_1"
      (pin passive line (at 0 3.81 270) (length 1.27) (name "" {_FONT.format('')}) (number "1" {_FONT.format('')}))
      (pin passive line (at 0 -3.81 90) (length 1.27) (name "" {_FONT.format('')}) (number "2" {_FONT.format('')}))
    )
  )"""


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def wrl() -> bytes:
    import model_geometry
    return model_geometry.wrl().encode()


def build(ao: Path) -> dict[str, bytes]:
    def show(path):
        return subprocess.run(['git', '-C', str(ao), 'show', f'{AO_COMMIT}:{path}'], check=True, capture_output=True).stdout
    rename = lambda data: data.replace(b'tzdm-ao', spec.LIB.encode())
    sources = {SYM: f'{AO_LIB}.kicad_sym'}
    sources |= {f'{spec.LIB}.pretty/{f}.kicad_mod': f'{AO_LIB}.pretty/{f}.kicad_mod' for f in FOOTPRINTS}
    sources |= {f'{spec.LIB}.3dshapes/{f}.wrl': f'{AO_LIB}.3dshapes/{f}.wrl' for f in WRLS}
    sources |= {f'packages/{f}.glb': f'hardware/shared/models/kicad-packages/{f}.glb' for f in MESHES}
    raw = {k: show(p) for k, p in sources.items()}
    out = {k: rename(v) if k.endswith('.kicad_mod') else v for k, v in raw.items()}
    text = raw[SYM].decode()
    symbols = [rename(block(text, f'(symbol "{name}"').encode()).decode() for name in SYMBOLS] + [POLYFUSE]
    out[SYM] = ('(kicad_symbol_lib\n  (version 20241209)\n  (generator "tzdm_b_mult_library")\n  (generator_version "10.0")\n  '
                + '\n  '.join(symbols) + '\n)\n').encode()
    out[WRL] = wrl()
    meshes = json.loads(show('hardware/shared/models/kicad-packages/manifest.json'))['packages']
    receipt = {'source': {'repository': 'https://github.com/Takazudo/tzdm-ao', 'commit': AO_COMMIT}, 'files': {}}
    for k, v in out.items():
        entry = {'sha256': sha(v)}
        if k in sources:
            entry |= {'from': sources[k], 'source_sha256': sha(raw[k])}
            entry['change'] = 'selected symbols, library name, own Polyfuse symbol' if k == SYM else 'library name only' if v != raw[k] else 'none'
        else:
            entry['generated_by'] = 'hardware/shared/gen/model_geometry.py'
        if k.startswith('packages/'):
            m = meshes[Path(k).stem]
            entry |= {'fidelity': f'family: {m["note"]}; display only, not proven for the fitted part', 'licence': MESH_LICENCE,
                      'step': f'kicad-packages3D 10.0.9 {m["step"]}', 'step_sha256': m['step_sha256']}
        receipt['files'][k] = entry
    return out | {RECEIPT: (json.dumps(receipt, indent=2) + '\n').encode()}


def check() -> list[str]:
    receipt = json.loads((LIBDIR / RECEIPT).read_text())
    problems = [f'{k}: differs from the receipt' for k, v in receipt['files'].items() if sha((LIBDIR / k).read_bytes()) != v['sha256']]
    present = {str(p.relative_to(LIBDIR)) for p in LIBDIR.rglob('*') if p.is_file()}
    problems += [f'{k}: not in the receipt' for k in sorted(present - set(receipt['files']) - {RECEIPT})]
    if (LIBDIR / WRL).read_bytes() != wrl():
        problems.append(f'{WRL}: differs from model_geometry.py')
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--ao', type=Path)
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if not a.check and not a.ao:
        ap.error('--ao PATH is required to rebuild')
    files = build(a.ao) if a.ao else {}
    if a.check:
        problems = check() + [f'{k}: differs from a rebuild' for k, v in files.items() if (LIBDIR / k).read_bytes() != v]
        for p in problems:
            print('FAIL', p)
        if not problems:
            print('PASS library matches its receipt' + (' and a rebuild from tzdm-ao' if a.ao else ''))
        return 1 if problems else 0
    for k, v in files.items():
        (LIBDIR / k).parent.mkdir(parents=True, exist_ok=True)
        (LIBDIR / k).write_bytes(v)
    print(f'{len(files)} files written')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
