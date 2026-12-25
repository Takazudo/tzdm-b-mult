#!/usr/bin/env python3
"""Schematic gate for all boards, from KiCad's own ERC and netlist exports.

    python3 verify.py [--mutate]

check_nets() traces the circuit from the jacks and the header with the data sheet pin numbers below, without reading
the specification: it also runs on a board's pad nets. The 3U has two boards: join() first merges their nets through the
connector pins that meet, so that the rules see the whole module. The netlist is then compared with the specification, and every
part with the component inventory. --mutate breaks a copy once per rule and requires the matching finding.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import spec  # noqa: E402

REPO = HERE.parents[2]
KICAD = '10.0.9'
INVENTORY = REPO / '.claude/skills/component-spec-audit/references/inventory.json'

# Data sheet pins. OPA4197 PW package (TI SBOS737): out, in-, in+ per section; V+ 4, V- 11.
OPA = {'A': ('1', '2', '3'), 'B': ('7', '6', '5'), 'C': ('8', '9', '10'), 'D': ('14', '13', '12')}
OPA_VP, OPA_VM = '4', '11'
CLAMP_A1, CLAMP_K2, CLAMP_MID = '1', '2', '3'       # BAV199 (Diodes DS30232): anode 1, cathode 2, series midpoint 3
CATHODE, ANODE = '1', '2'                           # D_SMA footprint: pad 1 is the cathode band
HEADER = {'-12': ('1', '2'), 'gnd': ('3', '4', '5', '6', '7', '8'), '+12': ('9', '10')}  # Doepfer A-100 10-pin bus
KINDS = {'HYCW-PJ301CM-146B': 'jack', 'OPA4197IPWR': 'opamp', 'BAV199-7-F': 'clamp', 'SS14-E3/61T': 'schottky', '1206L016WR': 'fuse',
         'PZ254V-12-10P': 'header', 'IDC2.54-01-05PZS': 'header', 'HX PZ2.54-1x3P TP-YQ': 'link', 'PM254V-11-03-H85': 'link',
         'SMTSO30120CTJ-B': 'spacer', 'RC0603FR-071ML': '1M', 'RC0603FR-0710KL': '10k', 'RC0603FR-074K7L': '4.7k', 'RC1206FR-071KL': '1k',
         'CL10C102JB8NNNC': 'comp', 'CC0603KRX7R9BB104': '100n', 'CL31A106KBHNNNE': '10u'}
FIELDS = ('MPN', 'Manufacturer', 'LCSC')


def kicad(*args) -> str:
    r = subprocess.run(['kicad-cli', *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'kicad-cli {" ".join(map(str, args))} failed: {r.stdout}{r.stderr}')
    return r.stdout.strip()


def read_netlist(path: Path):
    """({net name: set of (ref, pin)}, {ref: (MPN, manufacturer, LCSC code, footprint)})."""
    root = ET.parse(path).getroot()
    nets = {n.get('name'): {(x.get('ref'), x.get('pin')) for x in n.iter('node')} for n in root.iter('net')}
    parts = {c.get('ref'): (*(c.findtext(f'fields/field[@name="{f}"]') or '' for f in FIELDS), c.findtext('footprint').split(':')[-1])
             for c in root.iter('comp')}
    return nets, parts


class Trace:
    """Follows nets through parts, and collects findings instead of stopping."""

    def __init__(self, nets, kinds):
        self.nets, self.kinds, self.errors = nets, kinds, []
        self.at = {node: name for name, nodes in nets.items() for node in nodes}

    def need(self, ok, message):
        if not ok:
            self.errors.append(message)
        return ok

    def on(self, net, kind):
        """Pins of one kind of part on a net."""
        return sorted(n for n in self.nets.get(net, ()) if self.kinds.get(n[0]) == kind)

    def through(self, net, kind, label):
        """(reference, net on the other side) of the only two-pin part of this kind on a net."""
        found = self.on(net, kind)
        if not self.need(len(found) == 1, f'{label}: expected one {kind} on {net}, found {[r for r, _ in found]}'):
            return None, None
        ref, pin = found[0]
        return ref, self.at.get((ref, '2' if pin == '1' else '1'))

    def members(self, net, want, label):
        self.need(self.nets.get(net, set()) == set(want),
                  f'{label}: {net} holds {sorted(self.nets.get(net, set()) ^ set(want))} more or less than expected')


def join(boards: list[dict[str, set]]) -> tuple[dict[str, set], list[str]]:
    """Nets of a module from {net name: {(ref, pin)}} of each of its boards, and the findings about the connectors between them.

    Pin n of a plug meets pin n of the socket with the same reference. The names of the first board win, and the pins of the
    connectors and spacers drop out. The ground names of two boards mean the same net only because connector pins join them."""
    if len(boards) == 1:
        return boards[0], []
    front, core = boards
    errors, links = [], {(ref, str(n)) for ref, pins in spec.CONNECTORS.items() for n in range(1, len(pins) + 1)}
    for name, board in (('front', front), ('core', core)):
        have = {n for nodes in board.values() for n in nodes if n[0] in spec.CONNECTORS}
        if have != links:
            errors.append(f'connector pins of the {name} board differ: {sorted(have ^ links)}')
    out = {name: set(nodes) for name, nodes in front.items()}
    for name, nodes in core.items():
        pins = nodes & links
        touched = [k for k, v in out.items() if v & pins]
        for other in touched[1:]:
            errors.append(f'{name} of the core board joins {touched[0]} and {other} of the front board')
        for k in touched:
            out[k] |= nodes
        if not touched:
            if name in out:
                errors.append(f'{name} of the two boards is not joined by a connector')
                name += ' (core)'
            out[name] = set(nodes)
    ground = [ref for ref, pins in spec.CONNECTORS.items() if any((ref, str(n)) in front.get(spec.GND, ()) and (ref, str(n)) in core.get(spec.GND, ()) for n in range(1, len(pins) + 1))]
    if ground != list(spec.CONNECTORS):
        errors.append(f'connectors with a ground pin: {ground}, expected all')
    drop = {*spec.CONNECTORS, 'M1', 'M2'}
    return {k: {n for n in v if n[0] not in drop} for k, v in out.items()}, errors


def module_parts(module: str) -> dict[str, dict]:
    """Parts of all boards of a module without the connectors and spacers between them."""
    return {ref: p for board in spec.MODULES[module] for ref, p in spec.placed(board).items() if KINDS[p['MPN']] not in ('link', 'spacer')}


def check_nets(module: str, boards: list[dict[str, set]], kinds: dict[str, str] | None = None) -> list[str]:
    """Findings of the circuit rules on {net name: {(ref, pin)}} of each board of a module, from schematics or from board pads."""
    kinds = kinds or {ref: KINDS[p['MPN']] for ref, p in module_parts(module).items()}
    nets, joints = join(boards)
    t = Trace(nets, kinds)
    t.errors += joints
    gnd, vcc, vee = spec.GLOBAL
    header = [r for r, k in kinds.items() if k == 'header']
    t.need(len(header) == 1, f'expected one header, found {header}')
    rail = {name: {t.at.get((header[0], p)) for p in pins} for name, pins in HEADER.items()}
    t.need(rail['gnd'] == {gnd}, f'header ground pins are on {rail["gnd"]}')
    for name, supply, first, second in (('+12', vcc, ANODE, CATHODE), ('-12', vee, CATHODE, ANODE)):
        if not t.need(len(rail[name]) == 1, f'header {name} V pins are on {rail[name]}'):
            continue
        raw = next(iter(rail[name]))
        ref, middle = t.through(raw, 'schottky', f'{name} V entry')
        if ref is None:
            continue
        t.need(t.at.get((ref, first)) == raw and t.at.get((ref, second)) == middle, f'{name} V entry: {ref} is reversed')
        t.members(raw, [(header[0], p) for p in HEADER[name]] + [(ref, first)], f'{name} V entry')
        fuse, end = t.through(middle, 'fuse', f'{name} V entry')
        t.need(end == supply, f'{name} V entry: the fuse feeds {end}, not {supply}')
        t.members(middle, [(ref, second), (fuse, '1')], f'{name} V entry')
        bulk = [r for r, _ in t.on(supply, '10u') if {t.at.get((r, '1')), t.at.get((r, '2'))} == {supply, gnd}]
        t.need(len(bulk) == 1, f'{supply} has bulk capacitors {bulk}')

    owner, tips = {}, {}
    groups = list(spec.groups(module).items())
    for name, (jin, *outs) in groups:
        label = f'group {name}'
        tip = tips[name] = t.at.get((jin, 'T'))
        load, end = t.through(tip, '1M', f'{label} input, jack side')
        t.need(end == gnd, f'{label}: the 1M load ends on {end}')
        series, bus = t.through(tip, '4.7k', f'{label} input')
        clamps = t.on(bus, 'clamp')
        t.need([p for _, p in clamps] == [CLAMP_MID], f'{label}: clamp pins {clamps} on the shared input')
        for d, _ in clamps:
            t.need(t.at.get((d, CLAMP_A1)) == vee and t.at.get((d, CLAMP_K2)) == vcc, f'{label}: clamp {d} is not between the rails')
        amps = {r for r, _ in t.on(bus, 'opamp')}
        if not t.need(len(amps) == 1, f'{label}: op amps {sorted(amps)} on the shared input'):
            continue
        u = amps.pop()
        t.need(t.at.get((u, OPA_VP)) == vcc and t.at.get((u, OPA_VM)) == vee, f'{label}: {u} supply pins are wrong')
        mine = {load, series, u, *(d for d, _ in clamps)}
        used = {}
        for jack in outs:
            out = t.at.get((jack, 'T'))
            r_out, drive = t.through(out, '1k', f'{label} {jack}')
            r_fb, sense = t.through(out, '10k', f'{label} {jack} feedback')
            section = [s for s, pins in OPA.items() if t.at.get((u, pins[0])) == drive]
            if not t.need(len(section) == 1, f'{label} {jack}: {drive} is not one op amp output of {u}'):
                continue
            o, i, p = OPA[section[0]]
            used[section[0]] = jack
            t.need(t.at.get((u, i)) == sense, f'{label} {jack}: feedback does not return to {u} pin {i}')
            t.need(t.at.get((u, p)) == bus, f'{label} {jack}: {u} pin {p} is not on the shared input')
            cap, end = t.through(drive, 'comp', f'{label} {jack} compensation')
            t.need(end == sense, f'{label} {jack}: compensation ends on {end}')
            t.members(out, [(jack, 'T'), *(n for n in nets.get(out, ()) if n[0] in (r_out, r_fb))], f'{label} {jack} tip')
            t.members(drive, [(u, o), *(n for n in nets.get(drive, ()) if n[0] in (r_out, cap))], f'{label} {jack} drive')
            t.members(sense, [(u, i), *(n for n in nets.get(sense, ()) if n[0] in (r_fb, cap))], f'{label} {jack} feedback')
            mine |= {r_out, r_fb, cap}
            switch = t.at.get((jack, 'TN'))
            t.need(switch is None or (len(nets[switch]) == 1 and switch.startswith('unconnected-')), f'{jack}: switch contact is on {switch}')
        t.need(len(used) == len(outs), f'{label}: outputs share op amp sections {used}')
        for s in set(OPA) - set(used):
            o, i, p = OPA[s]
            t.need(t.at.get((u, p)) == gnd and t.at.get((u, o)) == t.at.get((u, i)), f'{label}: spare section {s} is not parked on ground')
            t.members(t.at.get((u, o)), [(u, o), (u, i)], f'{label} spare section')
        t.members(bus, [*clamps, *(n for n in nets.get(bus, ()) if n[0] == series), *((u, OPA[s][2]) for s in used)], f'{label} shared input')
        for jack in (jin, *outs):
            t.need(t.at.get((jack, 'S')) == gnd, f'{jack}: sleeve is on {t.at.get((jack, "S"))}')
        for ref in mine | {jin, *outs}:
            t.need(owner.setdefault(ref, name) == name, f'{ref} is shared by groups {owner[ref]} and {name}')
        switch = t.at.get((jin, 'TN'))
        want = gnd if name == groups[0][0] else tips[groups[0][0]]
        t.need(switch == want, f'{jin}: switch contact is on {switch}, expected {want}')
    first = groups[0][1][0]
    for name, (jin, *_) in groups:
        extra = [(j, 'TN') for _, (j, *_) in groups if j != first] if jin == first else []
        t.members(tips[name], [(jin, 'T'), *extra, *(n for n in nets.get(tips[name], ()) if n[0] in owner and kinds[n[0]] in ('1M', '4.7k', '10k'))],
                  f'group {name} input tip')
    for net, nodes in nets.items():
        shared = {owner[r] for r, _ in nodes if r in owner}
        t.need(len(shared) < 2 or net in spec.GLOBAL or net == tips[groups[0][0]], f'{net} joins groups {sorted(shared)}')
    for supply in (vcc, vee):
        n = sum(1 for r, _ in t.on(supply, '100n') if gnd in (t.at.get((r, '1')), t.at.get((r, '2'))))
        t.need(n == len(groups), f'{supply} has {n} decoupling capacitors for {len(groups)} op amps')
    return [f'{module}: {e}' for e in t.errors]


def inventory(variant: str) -> dict[str, tuple]:
    out = {}
    for line in json.loads(INVENTORY.read_text())['lines']:
        out |= {p['refdes']: (line['mpn'], line['manufacturer'], line['lcsc']) for p in line['placements'] if p['board'] == variant and not p['dnp']}
    return out


def check_board(root: Path, variant: str, erc=True) -> tuple[list[str], dict[str, set], dict[str, str]]:
    """(findings, nets, kinds) of one schematic."""
    sch = root / 'hardware' / variant / 'cad' / f'{variant}.kicad_sch'
    errors = []
    with tempfile.TemporaryDirectory() as d:
        if erc:
            kicad('sch', 'erc', '--severity-all', '--format', 'json', '-o', f'{d}/erc.json', sch)
            report = json.loads(Path(f'{d}/erc.json').read_text())
            errors += [f'{variant}: ERC {v["type"]}: {v["description"]}' for s in report['sheets'] for v in s['violations']]
        kicad('sch', 'export', 'netlist', '--format', 'kicadxml', '-o', f'{d}/net.xml', sch)
        nets, parts = read_netlist(Path(f'{d}/net.xml'))
    unknown = {r: p[0] for r, p in parts.items() if p[0] not in KINDS}
    if unknown:
        return errors + [f'{variant}: unknown parts {unknown}'], {}, {}
    at = {node: name for name, nodes in nets.items() for node in nodes}
    for pin, want in spec.nets(variant).items():
        have = at.pop(pin, None)
        if have != want and not (want is None and (have or '').startswith('unconnected-')):
            errors.append(f'{variant}: {pin} is on {have}, the specification says {want}')
    errors += [f'{variant}: unexpected pin {pin}' for pin in at]
    if (want := {r: (p['MPN'], p['Manufacturer'], p['LCSC'], p['footprint']) for r, p in spec.placed(variant).items()}) != parts:
        errors.append(f'{variant}: parts differ from the specification: {sorted(set(parts.items()) ^ set(want.items()))}')
    if (listed := inventory(variant)) != (have := {r: p[:3] for r, p in parts.items()}):
        errors.append(f'{variant}: parts differ from the inventory: {sorted(set(have.items()) ^ set(listed.items()))}')
    return errors, nets, {r: k for r, p in parts.items() if (k := KINDS[p[0]]) not in ('link', 'spacer')}


def check(root: Path, module: str, erc=True) -> list[str]:
    errors, boards, kinds = [], [], {}
    for variant in spec.MODULES[module]:
        found, nets, mine = check_board(root, variant, erc)
        errors += found
        boards.append(nets)
        if twice := kinds.keys() & mine.keys():
            errors.append(f'{module}: {sorted(twice)} are on two boards')
        kinds |= mine
    return errors + check_nets(module, boards, kinds) if all(boards) else errors


def move(node, net):
    """Mutation: put one pin on another net. Nets are named by one of their pins."""
    def change(nets):
        target = next(k for k, v in nets.items() if net in v or k == net)
        for nodes in nets.values():
            nodes.discard(node)
        nets[target].add(node)
    return change


def swap(ref):
    def change(nets):
        a, b = (next(k for k, v in nets.items() if (ref, p) in v) for p in '12')
        nets[a].remove((ref, '1')), nets[b].remove((ref, '2')), nets[a].add((ref, '2')), nets[b].add((ref, '1'))
    return change


def short(a, b):
    def change(nets):
        x, y = (next(k for k, v in nets.items() if n in v) for n in (a, b))
        nets[x] |= nets.pop(y)
    return change


# rule: (expected finding, change to the netlist of the whole 3U module)
MUTATIONS = {
    'the 1M behind the series resistor': (r'group A input, jack side: expected one 1M', move(('R1', '1'), ('R2', '2'))),
    'two outputs joined': (r'group A J2: expected one 1k', short(('J2', 'T'), ('J3', 'T'))),
    'feedback from the wrong side of the 1k': (r'group A J3 feedback: expected one 10k', move(('R7', '1'), ('U1', '7'))),
    'feedback to another section': (r'J2: feedback does not return', lambda n: (move(('R6', '2'), ('U1', '6'))(n), move(('R7', '2'), ('U1', '2'))(n))),
    'a compensation capacitor on another output': (r'J4: compensation ends on', move(('C5', '2'), ('U1', '2'))),
    'swapped op amp inputs': (r'J2: feedback does not return', lambda n: (move(('U1', '2'), ('R2', '2'))(n), move(('U1', '3'), ('R6', '2'))(n))),
    'a reversed clamp': (r'clamp D3 is not between the rails', swap('D3')),
    'a reversed Schottky on +12 V': (r'\+12 V entry: D1 is reversed', swap('D1')),
    'a reversed Schottky on -12 V': (r'-12 V entry: D2 is reversed', swap('D2')),
    'swapped header rails': (r'entry: D[12] is reversed', lambda n: [
        (move(('P5', a), ('D1', '2'))(n), move(('P5', b), ('D2', '1'))(n)) for a, b in (('1', '9'), ('2', '10'))]),
    'a header ground pin on a rail': (r'header ground pins', move(('P5', '3'), ('P5', '1'))),
    'swapped op amp supplies': (r'U2 supply pins are wrong', lambda n: (move(('U2', '4'), 'VEE')(n), move(('U2', '11'), 'VCC')(n))),
    'group B normalled to ground': (r'J5: switch contact is on GND', move(('J5', 'TN'), 'GND')),
    'group B normalled to an output': (r'J5: switch contact is on /FRONT/OUT_A1', move(('J5', 'TN'), ('J2', 'T'))),
    'group A not normalled to ground': (r'J1: switch contact is on', move(('J1', 'TN'), ('J2', 'T'))),
    'a connected output switch contact': (r'J7: switch contact is on', move(('J7', 'TN'), ('J6', 'T'))),
    'joined group inputs': (r'expected one 1M on /FRONT/IN_A, found', short(('J1', 'T'), ('J5', 'T'))),
    'joined buffer inputs': (r"clamp pins .*'D3'.*'D4'", short(('R2', '2'), ('R10', '2'))),
    'joined spare sections': (r'joins groups', short(('U1', '14'), ('U2', '14'))),
    'a sleeve off ground': (r'J3: sleeve is on', move(('J3', 'S'), ('J2', 'T'))),
    'a floating spare section': (r'spare section D is not parked', move(('U1', '12'), ('U1', '14'))),
    'a missing decoupling capacitor': (r'VEE has 1 decoupling', move(('C7', '2'), 'GND')),
}


def link_faults() -> dict:
    """rule: (expected finding, change to the nets of the front and the core board)."""
    def core(change):
        return lambda front, core: change(core)

    def turned(front, core):        # the core board plugged in the wrong way round
        for ref in spec.CONNECTORS:
            a, b = (next(k for k, v in core.items() if (ref, p) in v) for p in '13')
            core[a].remove((ref, '1')), core[b].remove((ref, '3')), core[a].add((ref, '3')), core[b].add((ref, '1'))
    return {
        'an input and an output swapped in a connector': (r'group A input, jack side', core(lambda n: (move(('P1', '1'), ('R1', '1'))(n), move(('P1', '2'), ('R3', '2'))(n)))),
        'connectors turned around': (r'connectors with a ground pin: \[\]', turned),
        'a connector without ground': (r"connectors with a ground pin: .*'P1', 'P2', 'P4'", core(move(('P3', '3'), 'unconnected'))),
        'a missing connector pin': (r'connector pins of the core board differ', core(lambda n: [v.discard(('P4', '2')) for v in n.values()])),
        'two outputs joined on the core board': (r'joins /FRONT/OUT_A1 and /FRONT/OUT_A2|joins /FRONT/OUT_A2 and /FRONT/OUT_A1', core(short(('R3', '2'), ('R4', '2')))),
    }


def mutate() -> int:
    variant = 'tzdm-b-mult-3u'

    def pins_by_net(board):
        nets = {}
        for pin, net in spec.nets(board).items():
            nets.setdefault(net or f'unconnected-({pin[0]}-{pin[1]})', set()).add(pin)
        return nets
    boards = [pins_by_net(b) for b in spec.MODULES[variant]]
    clean, _ = join(boards)
    assert not check_nets(variant, boards), check_nets(variant, boards)
    for label, (pattern, change) in MUTATIONS.items():
        nets = {k: set(v) for k, v in clean.items()}
        change(nets)
        found = [e for e in check_nets(variant, [nets]) if re.search(pattern, e)]
        if not found:
            print(f'FAIL accepts {label}: {check_nets(variant, [nets])}')
            return 1
        print(f'PASS rejects {label}: {found[0]}')
    for label, (pattern, change) in link_faults().items():
        copies = [{k: set(v) for k, v in b.items()} for b in boards]
        copies[1].setdefault('unconnected', set())
        change(*copies)
        found = [e for e in check_nets(variant, copies) if re.search(pattern, e)]
        if not found:
            print(f'FAIL accepts {label}: {check_nets(variant, copies)}')
            return 1
        print(f'PASS rejects {label}: {found[0]}')
    # The same rules on edited schematic files, to prove that the KiCad export path reaches them.
    files = {
        'a schematic with an open input': (r'R2.*is on|expected one 4.7k', 'buffer3-core', '(hierarchical_label "IN_TIP"', '(label "OPEN"', 1),
        'a schematic with another resistor': (r'differ from the inventory', 'buffer3-core', '"RC1206FR-071KL"', '"RC0603FR-0710KL"', 0),
    }
    for label, (pattern, sheet, old, new, nth) in files.items():
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(REPO / 'hardware', Path(d) / 'hardware', ignore=shutil.ignore_patterns('fab', 'assembly', 'drawings', '*.glb'))
            path = Path(d) / f'hardware/shared/{sheet}.kicad_sch'
            pieces = path.read_text().split(old)
            path.write_text(old.join(pieces[:nth + 1]) + new + old.join(pieces[nth + 1:]))
            found = [e for e in check(Path(d), variant, erc=False) if re.search(pattern, e)]
        if not found:
            print(f'FAIL accepts {label}')
            return 1
        print(f'PASS rejects {label}: {found[0][:160]}')
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--mutate', action='store_true')
    a = ap.parse_args()
    if (v := kicad('version')) != KICAD:
        raise SystemExit(f'requires KiCad {KICAD}, found {v}')
    with ThreadPoolExecutor() as pool:
        errors = [e for found in pool.map(lambda m: check(REPO, m), spec.MODULES) for e in found]
    for e in errors:
        print('FAIL', e)
    if errors:
        return 1
    print(f'PASS schematics: {len(spec.VARIANTS)} boards, ERC empty, circuit rules, specification and inventory agree')
    return mutate() if a.mutate else 0


if __name__ == '__main__':
    raise SystemExit(main())
