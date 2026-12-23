"""The circuit: a power sheet used once per board and a buffer sheet used once (1U) or twice (3U).

This is the only maintained electrical source. Every pin of every part is listed; None is a deliberate no-connect.
Orderable identities live here once; the evidence for them is in the component owner bundles.
"""
from __future__ import annotations

from core import Instance, Part, Sheet, designator

LIB = 'tzdm-b-mult'
JACK_FP = 'Jack_3.5mm_QingPu_WQP518MA'
HEADER_FP = 'PinHeader_2x05_P2.54mm_Vertical'
GND, VCC, VEE = 'GND', 'VCC', 'VEE'
GLOBAL = (GND, VCC, VEE)
OUTPUTS = 3

# kind: (symbol, prefix, value, footprint, MPN, manufacturer, LCSC code; empty = none adopted)
LINES = {
    'jack': ('WQP518MA', 'J', 'WQP518MA', JACK_FP, 'WQP518MA', 'Qingpu', ''),
    'opamp': ('OPA4197IPWR', 'U', 'OPA4197IPWR', 'TSSOP-14_4.4x5mm_P0.65mm', 'OPA4197IPWR', 'Texas Instruments', 'C2057327'),
    'clamp': ('BAV199-7-F', 'D', 'BAV199-7-F', 'SOT-23', 'BAV199-7-F', 'Diodes Incorporated', 'C155248'),
    'schottky': ('D_Schottky', 'D', 'SS14', 'D_SMA', 'SS14-E3/61T', 'Vishay', 'C47460'),
    'fuse': ('Polyfuse', 'F', '160mA 30V PTC', 'R_1206_3216Metric', '1206L016WR', 'Littelfuse', 'C151161'),
    'header': ('Conn_02x05_Odd_Even', 'P', 'PZ254V-12-10P', HEADER_FP, 'PZ254V-12-10P', 'XFCN', 'C492422'),
    '1M': ('R', 'R', '1M 1%', 'R_0603_1608Metric', 'RC0603FR-071ML', 'YAGEO', 'C105578'),
    '4.7k': ('R', 'R', '4.7k 1%', 'R_0603_1608Metric', 'RC0603FR-074K7L', 'YAGEO', 'C99782'),
    '10k': ('R', 'R', '10k 1%', 'R_0603_1608Metric', 'RC0603FR-0710KL', 'YAGEO', 'C98220'),
    '1k': ('R', 'R', '1k 1%', 'R_1206_3216Metric', 'RC1206FR-071KL', 'YAGEO', 'C131398'),
    'comp': ('C', 'C', '1n 50V C0G', 'C_0603_1608Metric', 'CL10C102JB8NNNC', 'Samsung Electro-Mechanics', 'C163508'),
    '100n': ('C', 'C', '100n 50V X7R', 'C_0603_1608Metric', 'CC0603KRX7R9BB104', 'YAGEO', 'C14663'),
    '10u': ('C', 'C', '10u 50V X5R', 'C_1206_3216Metric', 'CL31A106KBHNNNE', 'Samsung Electro-Mechanics', 'C13585'),
}


def _part(kind: str, ordinal: int, column: float, row: float, pins: dict[str, str | None], role: str, unit: int = 1) -> Part:
    symbol, prefix, value, fp, mpn, maker, lcsc = LINES[kind]
    return Part(symbol, prefix, ordinal, round(38.1 + 50.8 * column, 4), round(38.1 + 45.72 * row, 4), pins, value, f'{LIB}:{fp}',
                {'MPN': mpn, 'Manufacturer': maker, 'LCSC': lcsc, 'Role': role}, unit)


def _power() -> Sheet:
    header = {'1': 'NEG_RAW', '2': 'NEG_RAW', **{str(n): GND for n in range(3, 9)}, '9': 'POS_RAW', '10': 'POS_RAW'}
    parts = [
        _part('header', 1, 0, 1, header, 'Eurorack 10-pin: 1-2 -12 V (red stripe), 3-8 GND, 9-10 +12 V'),
        _part('schottky', 1, 1.5, 0, {'1': 'POS_D', '2': 'POS_RAW'}, '+12 V reverse polarity'),
        _part('fuse', 1, 2.5, 0, {'1': 'POS_D', '2': VCC}, '+12 V resettable fuse'),
        _part('10u', 1, 3.5, 0, {'1': VCC, '2': GND}, 'VCC bulk'),
        _part('schottky', 2, 1.5, 1.5, {'1': 'NEG_RAW', '2': 'NEG_D'}, '-12 V reverse polarity'),
        _part('fuse', 2, 2.5, 1.5, {'1': 'NEG_D', '2': VEE}, '-12 V resettable fuse'),
        _part('10u', 2, 3.5, 1.5, {'1': GND, '2': VEE}, 'VEE bulk'),
    ]
    parts += [Part('PWR_FLAG', '#FLG', n, round(38.1 + 50.8 * (n + 0.5), 4), 175.26, {'1': net}, 'PWR_FLAG', flag=True)
              for n, net in enumerate(GLOBAL, 1)]
    return Sheet('power', 'Power entry', tuple(parts))


# OPA4197 TSSOP-14 sections: (output, inverting, non-inverting)
SECTIONS = {1: ('1', '2', '3'), 2: ('7', '6', '5'), 3: ('8', '9', '10'), 4: ('14', '13', '12')}


def _buffer() -> Sheet:
    def section(unit, column, row, out, inv, non):
        o, i, p = SECTIONS[unit]
        return _part('opamp', 1, column, row, {o: out, i: inv, p: non}, 'three output drivers', unit)
    parts = [
        _part('jack', 1, 0, 0, {'T': 'IN_TIP', 'S': GND, 'TN': 'IN_SW'}, 'IN'),
        _part('1M', 1, 1, 0, {'1': 'IN_TIP', '2': GND}, 'input load, on the jack side'),
        _part('4.7k', 2, 2, 0, {'1': 'IN_TIP', '2': 'BUF'}, 'input series'),
        _part('clamp', 1, 3, 0, {'1': VEE, '2': VCC, '3': 'BUF'}, 'input clamp to the rails'),
        section(4, 5, 0, 'PARK', 'PARK', GND),
        _part('opamp', 1, 6, 0, {'4': VCC, '11': VEE}, 'three output drivers', 5),
        _part('100n', 4, 6, 1, {'1': VCC, '2': GND}, 'VCC decoupling'),
        _part('100n', 5, 6, 2, {'1': GND, '2': VEE}, 'VEE decoupling'),
    ]
    for n in range(1, OUTPUTS + 1):
        drive, sense, out = f'DRV{n}', f'FB{n}', f'OUT{n}'
        parts += [
            section(n, 0, n, drive, sense, 'BUF'),
            _part('comp', n, 1, n, {'1': drive, '2': sense}, f'OUT {n} loop compensation'),
            _part('1k', 2 + n, 2, n, {'1': drive, '2': out}, f'OUT {n} short protection'),
            _part('10k', 5 + n, 3, n, {'1': out, '2': sense}, f'OUT {n} feedback from the jack'),
            _part('jack', 1 + n, 4.5, n, {'T': out, 'S': GND, 'TN': None}, f'OUT {n}'),
        ]
    return Sheet('buffer3', 'One input, three buffered outputs', tuple(parts), ('IN_TIP', 'IN_SW'))


SHEETS = (_power(), _buffer())
_COUNT = {'J': 4, 'U': 1, 'R': 8, 'C': 5, 'D': 1}      # parts of one group
_AFTER_POWER = {'C': 2, 'D': 2}                         # numbers taken by the power sheet


def _group(index: int, switch: str, tip: str | None = None) -> Instance:
    name = 'AB'[index]
    return Instance('buffer3', name, {k: _AFTER_POWER.get(k, 0) + index * n for k, n in _COUNT.items()},
                    {'IN_TIP': tip, 'IN_SW': switch})


POWER = Instance('power', 'PWR', {}, {})
VARIANTS = {
    'tzdm-b-mult-1u': ('tzdm-b-mult-1u: 1 in, 3 out', (POWER, _group(0, GND))),
    # An unpatched B input follows the A input.
    'tzdm-b-mult-3u': ('tzdm-b-mult-3u: 2 x (1 in, 3 out)', (POWER, _group(0, GND, 'IN_A'), _group(1, 'IN_A'))),
}


def placed(variant: str) -> dict[str, dict]:
    """{reference: {kind fields}} of every real part, for boards, parts lists and checks."""
    sheets, out = {s.name: s for s in SHEETS}, {}
    for inst in VARIANTS[variant][1]:
        for p in sheets[inst.sheet].parts:
            if not p.flag:
                out[designator(p, inst)] = dict(value=p.value, footprint=p.footprint.split(':')[1], group=inst.name, **p.attributes)
    return out


def groups(variant: str) -> dict[str, list[str]]:
    """Group name to its jack references: the input, then the three outputs."""
    return {i.name: [f'J{n + i.first["J"]}' for n in range(1, OUTPUTS + 2)] for i in VARIANTS[variant][1] if i.sheet == 'buffer3'}


def nets(variant: str) -> dict[tuple[str, str], str | None]:
    """(reference, pin) to KiCad net name; None is unconnected."""
    sheets, out = {s.name: s for s in SHEETS}, {}
    for inst in VARIANTS[variant][1]:
        for p in sheets[inst.sheet].parts:
            if p.flag:
                continue
            for pin, net in p.pins.items():
                root = inst.wiring.get(net)
                if root is not None and root not in GLOBAL:
                    net = f'/{root}'
                elif (root or net) in GLOBAL:
                    net = root or net
                elif net is not None:
                    net = f'/{inst.name}/{net}'
                out[designator(p, inst), pin] = net
    return out
