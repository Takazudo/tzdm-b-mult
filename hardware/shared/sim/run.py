#!/usr/bin/env python3
"""Simulate one buffer group with its power entry, and write results.json.

    python3 hardware/shared/sim/run.py            # fetch the TI model if needed, run every gate, write results.json
    python3 hardware/shared/sim/run.py --check    # offline: the recorded results belong to the current circuit

The deck is built from gen/spec.py (the 1U variant). TI's licence does not allow redistribution, so the op amp model
stays in the git-ignored cache and only its URL and hashes are recorded here. Needs ngspice 42.
"""
from __future__ import annotations

import argparse
import cmath
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent / 'gen'))
import spec  # noqa: E402
from verify import OPA, OPA_VM, OPA_VP  # noqa: E402

VARIANT = 'tzdm-b-mult-1u'
RESULTS = HERE / 'results.json'
CACHE = ROOT / '.circuit-cache/models/SBOMA34'
MODEL = {'part': 'OPA4197IPWR (the model covers OPAx197)', 'title': 'TI OPAx197 PSpice Model (Rev. D), Final 1.3',
         'url': 'https://www.ti.com/lit/zip/SBOMA34',
         'zip_sha256': '9e55fcaa23d54cee025dda3fa9872b11c41c531f82e0802c2b93d51e943666e5',
         'file': 'OPAx197.LIB', 'file_sha256': 'fc5b020e63346e511bd808bf41c856b0150b000bcf8a41fe00eeececb1f422a5'}
# The model's noise generators have zero DC, AC and transient output but stall ngspice's operating point search.
NOISE = re.compile(r'(?s)\.SUBCKT VNSE_OPAx197 1 2 PARAMS: FLW=0\.1 GLF=0\.1352 RNV=35\.8\n.*?\.ENDS  VNSE_OPAx197')
NOISELESS = '.SUBCKT VNSE_OPAx197 1 2 PARAMS: FLW=0.1 GLF=0.1352 RNV=35.8\nVNOISELESS 1 2 0\n.ENDS  VNSE_OPAx197'

VOS_MAX = 100e-6          # OPA4197 offset limit at 25 C (SBOS737)
FUSE_R = 4.5              # 1206L016 R1max, one hour after reflow or a trip
R_1206_W = 0.25           # RC1206 rating at 70 C
CLAMP_A, OPA_IN_A = 0.160, 0.010   # BAV199 single-diode continuous current, OPA4197 input current limit
IQ_MAX = 4 * 1.5e-3       # four amplifiers, full temperature range
CABLES = (0, 100e-12, 330e-12, 1e-9, 3.3e-9, 10e-9)
CANDIDATES = (470e-12, 1e-9, 2.2e-9)
OUTS = {f'J{n + 1}': n for n in range(1, spec.OUTPUTS + 1)}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def circuit_digest() -> str:
    """Hash of everything the deck is built from: values, nets and this file's model constants."""
    parts = {r: p['value'] for r, p in spec.placed(VARIANT).items()}
    nets = sorted((r, p, n or '') for (r, p), n in spec.nets(VARIANT).items())
    return sha(json.dumps([parts, nets, FUSE_R, VOS_MAX, MODEL['file_sha256'], sha((HERE / 'diodes.lib').read_bytes())]).encode())


def model() -> Path:
    zipped = CACHE / 'SBOMA34.zip'
    if not zipped.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(MODEL['url'], headers={'User-Agent': 'Mozilla/5.0'})
        zipped.write_bytes(urllib.request.urlopen(request, timeout=60).read())
    data = zipped.read_bytes()
    if sha(data) != MODEL['zip_sha256']:
        raise SystemExit('NOT RUN: the TI model archive differs from the recorded hash; review the new revision')
    text = zipfile.ZipFile(io.BytesIO(data)).read(MODEL['file'])
    if sha(text) != MODEL['file_sha256']:
        raise SystemExit('NOT RUN: the TI model file differs from the recorded hash')
    patched, count = NOISE.subn(NOISELESS, text.decode('latin-1').replace('\r\n', '\n'))
    if count != 1:
        raise SystemExit('NOT RUN: the noise generator patch does not apply')
    out = CACHE / 'patched.lib'
    out.write_text(patched, encoding='latin-1')
    return out


def value(text: str) -> float:
    number, unit = re.match(r'([\d.]+)([pnukM]?)', text).groups()
    return float(number) * {'p': 1e-12, 'n': 1e-9, 'u': 1e-6, 'k': 1e3, 'M': 1e6, '': 1}[unit]


def node(net: str | None) -> str:
    return '0' if net == spec.GND else re.sub(r'\W+', '_', net or 'nc').strip('_').lower()


def deck(library: Path, control: str, vin='DC 0', rail=12.0, vos=0.0, comp=None, loads=None, loop=None, off=False) -> str:
    """loads: {jack: 'R... lines' tuple (ohm, farad)}; loop: output whose driver gets the loop-gain injection sources."""
    placed, nets = spec.placed(VARIANT), spec.nets(VARIANT)
    at = lambda ref, pin: node(nets[ref, pin])
    lines = [f'* {VARIANT}', f'.include "{library}"', f'.include "{HERE / "diodes.lib"}"',
             # Gear: trapezoidal integration collapses on the model's 1 F internal nodes (found in tzdm-ao).
             '.options method=gear abstol=1e-10']
    source = {'9': f'DC {0 if off else rail}', '1': f'DC {0 if off else -rail}'}
    for ref, p in placed.items():
        kind = p['MPN']
        if kind == 'HYCW-PJ301CM-146B':
            if ref == 'J1':
                lines.append(f'VIN {at(ref, "T")} 0 {vin}')
            else:
                ohm, farad = (loads or {}).get(ref, (100e3, 0))
                lines.append(f'RL{ref} {at(ref, "T")} 0 {ohm:g}')
                if farad:
                    lines.append(f'CL{ref} {at(ref, "T")} 0 {farad:g}')
        elif kind == 'PZ254V-12-10P':
            # With the module off, the supply rails of the case are taken as shorted to ground.
            lines += [f'VRAIL{pin} {at(ref, pin)} 0 {dc}' for pin, dc in source.items()]
        elif kind == 'OPA4197IPWR' and off:
            continue      # the model has no unpowered state; the source current bounds the input current instead
        elif kind == 'OPA4197IPWR':
            for s, (o, i, q) in OPA.items():
                drive = at(ref, o)
                own = f'{drive}_amp' if loop and drive == node(f'/A/DRV{OUTS[loop]}') else None
                lines += [f'VOS{s} vp{s} {at(ref, q)} DC {vos:g}', f'VIN{s} vm{s} {at(ref, i)} DC 0',
                          f'X{s} vp{s} vm{s} {at(ref, OPA_VP)} {at(ref, OPA_VM)} {own or drive} OPAx197']
                if own:
                    lines += [f'VINJ {own} {drive} DC 0 AC 1', f'IINJ 0 {drive} DC 0 AC 0']
        elif kind == 'BAV199-7-F':
            lines += [f'VCLAMP {at(ref, "3")} mid DC 0', f'X{ref}L {at(ref, "1")} mid BAV199_LEAK', f'X{ref}H mid {at(ref, "2")} BAV199_LEAK']
        elif kind == 'SS14-E3/61T':
            lines.append(f'D{ref} {at(ref, "2")} {at(ref, "1")} D_SS14_TYP')
        elif kind == '1206L016WR':
            lines.append(f'R{ref} {at(ref, "1")} {at(ref, "2")} {FUSE_R}')
        elif ref[0] == 'R':
            lines.append(f'{ref} {at(ref, "1")} {at(ref, "2")} {value(p["value"]):g}')
        elif ref[0] == 'C':
            c = comp if comp and p['MPN'] == 'CL10C102JB8NNNC' else value(p['value'])
            lines.append(f'{ref} {at(ref, "1")} {at(ref, "2")} {c:g}')
        else:
            raise SystemExit(f'no model for {ref} {kind}')
    return '\n'.join([*lines, '.control', 'set numdgt=12', control, '.endc', '.end']) + '\n'


def spice(text: str) -> list[list[float]]:
    """Rows of numbers that the deck wrote to out.txt with wrdata."""
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / '.spiceinit').write_text('set ngbehavior=psa\nset num_threads=1\nset noaskquit\n')
        (Path(d) / 'deck.cir').write_text(text)
        r = subprocess.run(['ngspice', '-b', 'deck.cir'], cwd=d, capture_output=True, text=True, timeout=300, env=dict(os.environ, HOME=d))
        files = sorted(Path(d).glob('out*'))
        if not files or re.search(r'(?m)^Error|Timestep too small|aborted', r.stdout + r.stderr):
            raise RuntimeError('ngspice failed:\n' + (r.stdout + r.stderr)[-2500:])
        return [[[float(v) for v in line.split()] for line in f.read_text().splitlines() if line.strip()] for f in files]


OUT_NODES = [f'v({node(f"/A/OUT{n}")})' for n in OUTS.values()]
IN_NODE = f'v({node("/A/IN_TIP")})'


def dc(library, names, volts=0.0, **kw) -> list[float]:
    """Settled values after the supplies rise in 1 ms and the input ramps to volts from 2 to 3 ms.

    A direct operating point at 10 V can land on a second solution of the TI model with the output near 2 V. A real start
    does not reach it: this ramp, a 1 us input step and power_up() all settle correctly."""
    return settle(library, f'PWL(0 0 2m 0 3m {volts:g})', names, **kw)


def settle(library, vin, names, **kw) -> list[float]:
    for step in ('10u', '7u', '4u', '2u', '1u'):          # the model sometimes needs another time grid to converge
        text = deck(library, f'tran {step} 5m uic\nwrdata out ' + ' '.join(names), vin=vin, **kw)
        text = re.sub(r'(?m)^(VRAIL.*) DC (\S+)$', r'\1 PWL(0 0 1m \2)', text)
        try:
            return spice(text)[0][-1][1::2]          # wrdata repeats the time before every value
        except RuntimeError as problem:
            failure = problem
    raise failure


def power_up(library, volts: float) -> float:
    """Worst output error after the supplies rise with the input already at volts."""
    row = settle(library, f'DC {volts}', [IN_NODE, *OUT_NODES], rail=11.4)
    return max(abs(o - row[0]) for o in row[1:])


def loop_gain(library, jack, comp, cable):
    """(phase margin, crossover) by Middlebrook's double injection at the driver output."""
    drive = node(f'/A/DRV{OUTS[jack]}')
    # Voltage injection gives Tv from the two sides of VINJ, current injection gives Ti from the two currents.
    control = (f'ac dec 200 1k 100meg\nlet tv=-v({drive}_amp)/v({drive})\nwrdata out1 tv\n'
               f'alter vinj ac=0\nalter iinj ac=1\nac dec 200 1k 100meg\nlet ti=-i(vinj)/(i(vinj)+1)\nwrdata out2 ti')
    v, i = spice(deck(library, control, comp=comp, loads={jack: (100e3, cable)}, loop=jack))
    points = []
    for (f, a, b), (_, c, d) in zip(v, i):
        tv, ti = complex(a, b), complex(c, d)
        points.append((f, (tv * ti - 1) / (tv + ti + 2)))
    phase, last = 0.0, None
    for n, (f, t) in enumerate(points):
        phase = cmath.phase(t) if last is None else phase + cmath.phase(t / last)
        last = t
        if abs(t) < 1:
            return math.degrees(phase) + 180, f
    raise RuntimeError('no crossover')


def response(library, comp, cable=1e-9):
    out = node(f'/A/OUT1')
    rows = spice(deck(library, f'ac dec 100 10 1meg\nwrdata out v({out})', vin='DC 0 AC 1', comp=comp,
                      loads={j: (100e3, cable) for j in OUTS}))[0]
    gain = [(f, 20 * math.log10(abs(complex(a, b)))) for f, a, b in rows]
    at20k = min(gain, key=lambda g: abs(math.log(g[0] / 20e3)))[1]
    return at20k, max(g for _, g in gain)


def gates(library: Path) -> dict:
    chosen = value(spec.LINES['comp'][2])
    jobs, pool = {}, ThreadPoolExecutor(os.cpu_count())
    for rail in (11.4, 12.0, 12.6):
        for v in (-5, -2.5, 0, 2.5, 5):
            for vos in (-VOS_MAX, VOS_MAX):
                jobs['dc', rail, v, vos] = pool.submit(dc, library, [IN_NODE, *OUT_NODES], volts=v, rail=rail, vos=vos)
    for v in (-10, 10):
        jobs['range', v] = pool.submit(dc, library, [IN_NODE, *OUT_NODES], volts=v, rail=11.4)
    for jack in OUTS:
        for cable in CABLES:
            jobs['loop', chosen, jack, cable] = pool.submit(loop_gain, library, jack, chosen, cable)
    for comp in CANDIDATES:
        jobs['response', comp] = pool.submit(response, library, comp)
        for cable in CABLES:
            jobs.setdefault(('loop', comp, 'J2', cable), pool.submit(loop_gain, library, 'J2', comp, cable))
    drives = [f'v({node(f"/A/DRV{n}")})' for n in OUTS.values()]
    for v in (-10, -5, 5, 10):
        jobs['open', v] = pool.submit(dc, library, OUT_NODES, volts=v, rail=12.6)
        for jack in OUTS:
            jobs['short', v, jack] = pool.submit(dc, library, [*OUT_NODES, *drives], volts=v, rail=12.6, loads={jack: (1e-3, 0)})
    for v in (-10, 10):
        jobs['power-up', v] = pool.submit(power_up, library, v)
    supply = ['i(vrail9)', 'i(vrail1)']
    jobs['quiescent'] = pool.submit(dc, library, supply)
    for v in (-10, 10):
        jobs['all shorted', v] = pool.submit(dc, library, supply, volts=v, rail=12.6, loads={j: (1e-3, 0) for j in OUTS})
    for v in (-12, 12):
        jobs['off', v] = pool.submit(dc, library, ['i(vclamp)', 'i(vin)'], volts=v, off=True)
    r = {k: j.result() for k, j in jobs.items()}

    table = {}
    def gate(name, limit, result, passed, **detail):
        table[name] = {'limit': limit, 'result': result, 'status': 'PASS' if passed else 'FAIL', **detail}
    err, where = max((max(abs(o - row[0]) for o in row[1:]), k[1:]) for k, row in r.items() if k[0] == 'dc')
    gate('DC error, IN jack to OUT jack, +/-5 V, 100 k load, 11.4 to 12.6 V rails', '0.5 mV or less, offset limit included',
         f'{err * 1e3:.3f} mV', err <= 0.5e-3, worst=f'rails {where[0]} V, input {where[1]} V, offset {where[2] * 1e6:.0f} uV')
    err = max(abs(o - row[0]) for k, row in r.items() if k[0] == 'range' for o in row[1:])
    gate('Range, +/-10 V into 100 k at 11.4 V rails', 'no clipping (error 1 mV or less)', f'{err * 1e3:.3f} mV', err <= 1e-3)
    margins = {k[2:]: v for k, v in r.items() if k[0] == 'loop' and k[1] == chosen}
    (jack, cable), (pm, fc) = min(margins.items(), key=lambda kv: kv[1][0])
    gate('Loop phase margin, each output, 0 to 10 nF', '45 degrees or more', f'{pm:.1f} degrees', pm >= 45,
         worst=f'{jack}, {cable * 1e9:g} nF, crossover {fc / 1e6:.2f} MHz')
    level, peak = r['response', chosen]
    gate('Response at 20 kHz with 1 nF', 'within 0.5 dB', f'{level:+.3f} dB', abs(level) <= 0.5, peak=f'{peak:+.2f} dB up to 1 MHz')
    moved = watts = amp = 0.0
    for k, row in r.items():
        if k[0] == 'short':
            n = OUTS[k[2]] - 1
            moved = max(moved, *(abs(row[m] - r['open', k[1]][m]) for m in range(3) if m != n))
            volts = abs(row[3 + n] - row[n])
            watts, amp = max(watts, volts ** 2 / 1e3), max(amp, volts / 1e3)
    gate('One output shorted to GND', f'others move 1 mV or less; 1 k below {R_1206_W} W', f'{moved * 1e3:.3f} mV, {watts:.3f} W',
         moved <= 1e-3 and watts <= R_1206_W, current=f'{amp * 1e3:.1f} mA')
    clamp = max(abs(row[0]) for k, row in r.items() if k[0] == 'off')
    total = max(abs(row[1]) for k, row in r.items() if k[0] == 'off')
    gate('+/-12 V into IN with the module off', f'clamp {CLAMP_A * 1e3:.0f} mA; op amp inputs {OPA_IN_A * 1e3:.0f} mA or less',
         f'clamp {clamp * 1e3:.2f} mA; source {total * 1e3:.2f} mA in total', clamp <= CLAMP_A and total <= OPA_IN_A,
         note='The unpowered op amp has no model. The current from the source flows through the 4.7 k resistor and bounds every input current.')
    report = {
        'compensation': {f'{c * 1e12:.0f} pF': {'phase margin (degrees) by cable': {f'{cl * 1e9:g} nF': round(r['loop', c, 'J2', cl][0], 1) for cl in CABLES},
                                                'response at 20 kHz (dB)': round(r['response', c][0], 3), 'peak (dB)': round(r['response', c][1], 2)}
                         for c in CANDIDATES},
        'power-up with +/-10 V already at the input, 11.4 V rails: final error (mV)': round(max(v for k, v in r.items() if k[0] == 'power-up') * 1e3, 3),
        'supply current, one group': {
            'no load, model typical (mA per rail)': round(max(map(abs, r['quiescent'])) * 1e3, 2),
            'no load, data sheet maximum (mA per rail)': IQ_MAX * 1e3,
            'all outputs shorted at 10 V input, 12.6 V rails (mA)': round(max(abs(i) for k, row in r.items() if k[0] == 'all shorted' for i in row) * 1e3, 1)},
    }
    return {'gates': table, 'report': report}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.check:
        data = json.loads(RESULTS.read_text())
        if data['circuit_sha256'] != circuit_digest():
            print('FAIL the circuit changed after the simulation: run hardware/shared/sim/run.py')
            return 1
        bad = {k: g['status'] for k, g in data['gates'].items() if g['status'] != 'PASS'}
        print(f'FAIL simulation gates {bad}' if bad else f'PASS {len(data["gates"])} recorded simulation gates belong to this circuit')
        return 1 if bad else 0
    version = re.search(r'ngspice-(\d+)', subprocess.run(['ngspice', '--version'], capture_output=True, text=True).stdout)[1]
    out = {'circuit_sha256': circuit_digest(), 'variant': VARIANT, 'ngspice': version, 'model': MODEL,
           'model_note': 'Noise generators removed for convergence: noise is not simulated. Diodes are data-sheet fits. 25 C, typical op amp except the offset.',
           **gates(model())}
    RESULTS.write_text(json.dumps(out, indent=2) + '\n')
    for name, g in out['gates'].items():
        print(g['status'], name + ':', g['result'], g.get('worst', ''))
    return 0 if all(g['status'] == 'PASS' for g in out['gates'].values()) else 1


if __name__ == '__main__':
    raise SystemExit(main())
