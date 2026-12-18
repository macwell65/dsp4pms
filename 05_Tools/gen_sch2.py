# -*- coding: utf-8 -*-
"""DualESS PMS - wired (conventional) schematic generator, all sheets A3.
Same netlist as design.py; layout = IC pin fan-out rows + series chains + shunts + decoupling banks."""
import os, sys, uuid, math, copy, re
sys.path.insert(0, os.path.dirname(__file__))
from sexp import parse, dump, find, find1, Str
from libs import get_symbol, pins as sym_pins
import design as D
from desc_en import en

OUT = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/pms/kicad'
PROJ = 'DualESS_PMS'
U = lambda: str(uuid.uuid4())
ROOT_UUID = U()
G = 2.54

# ---------------- symbols ----------------
import gen_sch as OLD  # reuse custom AMC symbol (module runs; writes old files into OUT - we overwrite below)
CUSTOM = OLD.CUSTOM
_sym = {}
def symdef(lib):
    if lib not in _sym:
        _sym[lib] = CUSTOM[lib] if lib in CUSTOM else get_symbol(lib)
    return _sym[lib]
_pins = {}
def vis_pins(lib):
    """visible pins with unrotated schematic offset (x,-y) and outward unit vector"""
    if lib not in _pins:
        out, seen = [], set()
        for q in sym_pins(symdef(lib)):
            if q['hide'] or q['type'] == 'no_connect' and False:
                continue
            key = (q['x'], q['y'])
            if key in seen: continue
            seen.add(key)
            a = math.radians(q['ang'] + 180)
            out.append(dict(num=q['num'], name=q['name'], type=q['type'], ox=q['x'], oy=-q['y'],
                            dx=round(math.cos(a)), dy=-round(math.sin(a))))
        _pins[lib] = out
    return _pins[lib]

def rot(x, y, r):
    a = math.radians(r); c, s = round(math.cos(a)), round(math.sin(a))
    return x * c + y * s, -x * s + y * c

def bbox_lib(lib):
    return OLD.bbox(symdef(lib))

# ---------------- netlist ----------------
PART = {p['ref']: p for p in D.PARTS}
NETCON = {}
for p in D.PARTS:
    for pin, n in p['pins'].items():
        if n != 'NC':
            NETCON.setdefault(n, []).append((p['ref'], pin))

RAIL_FIX = {'GND', '+3V3', '+5V', '+24V', 'PE', '+3V3A', 'DI_COM', '+15V_S', '-15V_S', 'SENS_0V'}
def is_rail(n):
    return n in RAIL_FIX or re.match(r'HGND\d$', n) or re.match(r'CAN\d_(GISO|GND2)$', n) or re.match(r'AMC\d_DCDCHGND$', n)

def npins(p):
    return len(vis_pins(p['lib']))
def is_2pin(p):
    return npins(p) == 2 and not p['lib'].startswith(('Connector', 'Mechanical')) and p['lib'] != 'power:PWR_FLAG'
def far(p, net):
    a, b = p['pins']['1'], p['pins']['2']
    return b if a == net else a
SERIES_PREF = {'R': 0, 'F': 0, 'L': 0, 'FB': 0, 'D': 1, 'TH': 1, 'C': 2}
def pref(p):
    return SERIES_PREF.get(re.match(r'[A-Z]+', p['ref']).group(0), 3)

claimed = set()
DBG = []

# ---------------- primitives ----------------
class Block:
    def __init__(s, name, sheet):
        s.name, s.sheet = name, sheet
        s.sym, s.wire, s.lab, s.pwr, s.junc, s.nc, s.txt = [], [], [], [], [], [], []
    def add_sym(s, ref, x, y, r, fields='auto'):
        s.sym.append([ref, x, y, r, fields])
        p = PART[ref]
        res = {}
        for q in vis_pins(p['lib']):
            ox, oy = rot(q['ox'], q['oy'], r)
            dx, dy = rot(q['dx'], q['dy'], r)
            res[q['num']] = (x + ox, y + oy, round(dx), round(dy))
        return res
    def w(s, x1, y1, x2, y2):
        if abs(x1 - x2) > 1e-6 or abs(y1 - y2) > 1e-6:
            s.wire.append([x1, y1, x2, y2])
    def label(s, net, x, y, ang):
        s.lab.append([net, x, y, ang])
    def rail_end(s, net, x, y, d):
        """terminate at point (x,y) with outward direction d=(dx,dy): power symbol or label"""
        if net in D.POWER_NETS:
            ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[d]
            if net == 'GND':
                r = {270: 0, 0: 90, 90: 180, 180: 270}[ang]
            else:
                r = {90: 0, 180: 90, 270: 180, 0: 270}[ang]
            s.pwr.append([net, x, y, r])
        else:
            ex, ey = x + d[0] * G, y + d[1] * G
            s.w(x, y, ex, ey)
            ang = {(1, 0): 0, (0, -1): 90, (-1, 0): 180, (0, 1): 270}[d]
            s.label(net, ex, ey, ang)

# 2-pin placement: near pin at A, far pin along d
def place2(B, ref, near_net, A, d):
    p = PART[ref]
    vp = vis_pins(p['lib'])
    nn = '1' if p['pins']['1'] == near_net else '2'
    fn = '2' if nn == '1' else '1'
    qn = next(q for q in vp if q['num'] == nn); qf = next(q for q in vp if q['num'] == fn)
    for r in (0, 90, 180, 270):
        nx, ny = rot(qn['ox'], qn['oy'], r); fx, fy = rot(qf['ox'], qf['oy'], r)
        vx, vy = fx - nx, fy - ny
        L = math.hypot(vx, vy)
        if L > 0 and abs(vx / L - d[0]) < 1e-6 and abs(vy / L - d[1]) < 1e-6:
            sx, sy = A[0] - nx, A[1] - ny
            B.add_sym(ref, sx, sy, r)
            return (A[0] + vx, A[1] + vy), L
    # pins not collinear (rare): fall back - place vertical, wire both
    raise SystemExit(f'cannot orient {ref}')

# ---------------- row builder ----------------
def node_parts(net, exclude):
    """unclaimed 2-pin parts on net"""
    res = []
    for ref, pin in NETCON.get(net, []):
        p = PART[ref]
        if ref in claimed or ref in exclude or not is_2pin(p): continue
        if ref not in [r for r in res]:
            res.append(ref)
    return res

def nonshunt_degree(net, incoming):
    c = 0
    for ref, pin in NETCON.get(net, []):
        if ref == incoming: continue
        p = PART[ref]
        if is_2pin(p) and is_rail(far(p, net)): continue
        c += 1
    return c

def build_row(B, net, P0, out, drawn, first=True, incoming=None, depth=0, start_pin=None):
    """draw from node point P0 along direction out=(+-1,0). Returns (max_u_extent, max_down)."""
    x0, y0 = P0
    drawn.add(net)
    stop = False
    if is_rail(net):
        stop = True
    elif not first and nonshunt_degree(net, incoming) >= 2:
        stop = True
    parts = [] if stop else node_parts(net, set())
    shunts = [r for r in parts if is_rail(far(PART[r], net))]
    series = [r for r in parts if r not in shunts]
    series.sort(key=lambda r: pref(PART[r]))
    inline = series[0] if series else None
    branches = series[1:]
    for r in parts: claimed.add(r)
    # does this node need a label?
    con_here = set(NETCON.get(net, []))
    vis_here = set()
    for r in parts:
        vis_here |= {c for c in con_here if c[0] == r}
    if incoming: vis_here |= {c for c in con_here if c[0] == incoming}
    if first and start_pin: vis_here.add(start_pin)
    # stacked hidden pins (same location) of the start pin count as drawn
    if first and start_pin:
        sp = start_pin
        p_ = PART[sp[0]]
        for q in sym_pins(symdef(p_['lib'])):
            if q['hide'] and (sp[0], q['num']) in con_here: vis_here.add((sp[0], q['num']))
    other_parts = {v[0] for v in vis_here} - ({start_pin[0]} if start_pin else set())
    need_label = any(c not in vis_here and (c[0] not in other_parts) for c in con_here)
    cur = (x0, y0)
    pts = [cur]
    maxdown = 0
    u = 0
    if need_label and not is_rail(net):
        # label sits on the wire at node; if nothing follows, draw a short stub
        pass
    # shunts and branches hang down
    hang = [(r, True) for r in shunts] + [(r, False) for r in branches]
    lab_slot = need_label and not is_rail(net) and (hang or inline)
    if lab_slot:
        u += 5.08
        A = (x0 + out * u, y0)
        B.w(cur[0], cur[1], A[0], A[1]); cur = A
        B.junc.append(A)
        B.w(A[0], A[1], A[0], A[1] + G)
        B.label(net, A[0], A[1] + G, 270)
        maxdown = max(maxdown, G + len(net) * 1.15 + 2)
    for i, (r, is_sh) in enumerate(hang):
        u += (5.08 if i == 0 else 10.16)
        A = (x0 + out * u, y0)
        B.w(cur[0], cur[1], A[0], A[1]); cur = A
        B.junc.append(A)
        fp, L = place2(B, r, net, A, (0, 1))
        fnet = far(PART[r], net)
        B.rail_end(fnet, fp[0], fp[1], (0, 1))
        extra_ = 7.62 if fnet in D.POWER_NETS else 2.54 + len(fnet) * 1.15 + 2
        maxdown = max(maxdown, L + extra_)
    ext = u
    if inline:
        u += 10.16 if (hang or lab_slot) else 5.08
        A = (x0 + out * u, y0)
        B.w(cur[0], cur[1], A[0], A[1]); cur = A
        fp, L = place2(B, inline, net, A, (out, 0))
        u += L
        nnet = far(PART[inline], net)
        e2, d2 = build_row(B, nnet, fp, out, drawn, False, inline, depth + 1)
        ext = u + e2; maxdown = max(maxdown, d2)
    else:
        # end of row
        if need_label and not is_rail(net):
            u += 2.54
            A = (x0 + out * u, y0)
            B.w(cur[0], cur[1], A[0], A[1]); cur = A
            B.label(net, A[0], A[1], 0 if out > 0 else 180)
            ext = u + len(net) * 1.1 + 4
        elif is_rail(net) and not first:
            B.rail_end(net, cur[0], cur[1], (out, 0)); ext = u + 6
        elif first and is_rail(net):
            B.rail_end(net, cur[0], cur[1], (out, 0)); ext = u + 6
    # junction marks only where 3 items meet: remove a junction at the last hang point if nothing continues
    if (hang or lab_slot) and not inline:
        B.junc.pop()
    return ext, maxdown

# ---------------- IC block ----------------
def ic_block(ref):
    p = PART[ref]
    B = Block(ref, p['sheet'])
    B._pin_owner = ref
    pins = B.add_sym(ref, 0, 0, 0)
    vp = {q['num']: q for q in vis_pins(p['lib'])}
    sides = {'L': [], 'R': [], 'T': [], 'B': []}
    for num, (x, y, dx, dy) in pins.items():
        net = p['pins'].get(num)
        if net is None:
            if vp[num]['type'] == 'no_connect': continue
            raise SystemExit(f'unassigned {ref}.{num}')
        if net == 'NC':
            B.nc.append((x, y)); continue
        side = {(-1, 0): 'L', (1, 0): 'R', (0, -1): 'T', (0, 1): 'B'}[(dx, dy)]
        sides[side].append((y if side in 'LR' else x, num, x, y, net))
    # top/bottom: stub + rail/label
    for side, d in (('T', (0, -1)), ('B', (0, 1))):
        for _, num, x, y, net in sides[side]:
            if is_rail(net):
                B.rail_end(net, x, y, d)
            else:
                ex, ey = x + d[0] * G, y + d[1] * G
                B.w(x, y, ex, ey)
                B.label(net, ex, ey, 90 if d[1] < 0 else 270)
    # left / right fan-out rows
    for side, out in (('L', -1), ('R', 1)):
        lst = sorted(sides[side])
        n = len(lst)
        if not n: continue
        px = lst[0][2]
        rowy = None
        for i, (_, num, x, y, net) in enumerate(lst):
            jog = px + out * G * (n - i)
            xc = px + out * G * (n + 1)
            r = y if rowy is None else max(y, rowy)
            r = round(r / 1.27) * 1.27
            B.w(x, y, jog, y); B.w(jog, y, jog, r); B.w(jog, r, xc, r)
            if r != y: pass
            drawn = set()
            ext, down = build_row(B, net, (xc, r), out, drawn, True, None, 0, (ref, num))
            DBG.append((ref, num, net, round(ext)))
            rowy = r + max(G * 2, down + G * 2) if down else r + G * 2
    return B

def bank_block(name, sheet, refs):
    B = Block(name, sheet); B._pin_owner = None
    x = 0
    for r in refs:
        p = PART[r]; claimed.add(r)
        n1, n2 = p['pins']['1'], p['pins']['2']
        # positive rail on top
        top, bot = (n1, n2) if n2 in ('GND',) or re.search(r'GND|GISO|HGND', n2) else (n2, n1)
        fp, L = place2(B, r, top, (x, 0), (0, 1))
        B.rail_end(top, x, 0, (0, -1))
        B.rail_end(bot, fp[0], fp[1], (0, 1))
        x += 10.16
    return B

def free_block(name, sheet, refs):
    B = Block(name, sheet); B._pin_owner = None
    y = 0
    while True:
        rem = [r for r in refs if r not in claimed]
        if not rem: break
        r0 = rem[0]; p = PART[r0]
        n1, n2 = p['pins']['1'], p['pins']['2']
        start = n1 if not is_rail(n1) else n2
        # prefer the end with fewest unclaimed parts (chain start)
        cands = [n for n in (n1, n2) if not is_rail(n)]
        if cands:
            start = min(cands, key=lambda n: (len(node_parts(n, set())), n))
        B.label(start, 0, y, 180)
        ext, down = build_row(B, start, (0, y), 1, set(), True, None)
        y += max(G * 3, down + G * 2)
    return B

def single_block(ref):
    B = ic_block(ref)
    return B

# ---------------- build all blocks ----------------
ICS = [p for p in D.PARTS if not p['ref'].startswith('#') and not is_2pin(p)]
ICS.sort(key=lambda p: (D.SHEETS.index(p['sheet']), -npins(p)))
order = []
# process main ICs (>=8 pins) first, then smaller multi-pin parts, so ICs claim their passives
for stage in (lambda p: npins(p) >= 8, lambda p: npins(p) < 8):
    for p in ICS:
        if stage(p):
            order.append(ic_block(p['ref']))
# decoupling banks per cluster, free chains per cluster
clusters = []
for p in D.PARTS:
    c = (p['sheet'], p['cluster'] or 'MISC')
    if c not in clusters: clusters.append(c)
extra = []
for sh, cl in clusters:
    refs = [p['ref'] for p in D.PARTS if p['sheet'] == sh and (p['cluster'] or 'MISC') == cl and is_2pin(p) and p['ref'] not in claimed]
    bank = [r for r in refs if is_rail(PART[r]['pins']['1']) and is_rail(PART[r]['pins']['2'])]
    if bank: extra.append(bank_block(f'{cl} decoupling', sh, bank))
    rest = [r for r in refs if r not in claimed]
    if rest: extra.append(free_block(f'{cl}', sh, rest))
# PWR_FLAGs block
flags = Block('PWR_FLAG', 'POWER'); flags._pin_owner = None
fx = 0
for p in D.PARTS:
    if p['lib'] == 'power:PWR_FLAG':
        pp = flags.add_sym(p['ref'], fx, 0, 0)
        x, y, dx, dy = pp['1']
        flags.w(x, y, x, y + G)
        flags.label(p['pins']['1'], x, y + G, 270)
        fx += 12.7
extra.append(flags)
blocks = order + extra
left = [p['ref'] for p in D.PARTS if not p['ref'].startswith('#') and is_2pin(p) and p['ref'] not in claimed]
assert not left, left

# ---------------- bbox per block ----------------
def block_bbox(B):
    xs, ys = [], []
    for ref, x, y, r, _ in B.sym:
        mnx, mny, mxx, mxy = bbox_lib(PART[ref]['lib'])
        for cx, cy in ((mnx, -mny), (mxx, -mxy), (mnx, -mxy), (mxx, -mny)):
            ox, oy = rot(cx, cy, r); xs.append(x + ox); ys.append(y + oy)
        # fields
        ys.append(y - 6); ys.append(y + 6); xs.append(x + 12)
    for x1, y1, x2, y2 in B.wire: xs += [x1, x2]; ys += [y1, y2]
    for n, x, y, a in B.lab:
        L = len(n) * 1.15 + 3
        if a == 0: xs.append(x + L)
        elif a == 180: xs.append(x - L)
        elif a == 90: ys.append(y - L)
        else: ys.append(y + L)
        xs.append(x); ys.append(y)
    for n, x, y, r in B.pwr: xs += [x - 3, x + 3]; ys += [y - 5, y + 5]
    for x, y in B.nc: xs.append(x); ys.append(y)
    return min(xs) - 3, min(ys) - 5, max(xs) + 3, max(ys) + 3

# arrange IC-related banks: put each sheet's blocks in sheet order
blocks.sort(key=lambda B: D.SHEETS.index(B.sheet))
PX0, PY0, PX1, PY1 = 20.32, 22.86, 403.86, 248.92   # A3 usable (title block below 255)
pages = []
for sh in D.SHEETS:
    bl = [B for B in blocks if B.sheet == sh]
    for B in bl:
        x0, y0, x1, y1 = block_bbox(B); B.bb = (x0, y0); B.size = (x1 - x0, y1 - y0)
    bl.sort(key=lambda B: -B.size[0] * B.size[1])
    spages = []
    for B in bl:
        w, h = B.size
        if w > PX1 - PX0 or h > PY1 - PY0:
            print('WARN block larger than A3 usable:', B.name, round(w), round(h))
        placed_ = False
        for pg in spages:
            for shf in pg['shelves']:
                if h <= shf['h'] + 0.01 and shf['x'] + w <= PX1:
                    pos = (shf['x'], shf['y']); shf['x'] += w + 7.62; placed_ = True; break
            if not placed_ and pg['ytop'] + h <= PY1:
                shf = dict(x=PX0, y=pg['ytop'], h=h); pg['shelves'].append(shf)
                pos = (PX0, pg['ytop']); shf['x'] += w + 7.62; pg['ytop'] += h + 5.08; placed_ = True
            if placed_:
                pg['blocks'].append(B); break
        if not placed_:
            pg = dict(sheet=sh, blocks=[B], shelves=[], ytop=PY0)
            shf = dict(x=PX0, y=PY0, h=h); pg['shelves'].append(shf)
            pos = (PX0, PY0); shf['x'] += w + 7.62; pg['ytop'] += h + 5.08
            spages.append(pg)
        x0, y0 = B.bb
        B.off = (math.ceil((pos[0] - x0) / G) * G, math.ceil((pos[1] - y0) / G) * G)
    pages += spages

# global/local label decision by page
net_pages = {}
for i, pg in enumerate(pages):
    for B in pg['blocks']:
        for ref, *_ in B.sym:
            for n in PART[ref]['pins'].values():
                if n != 'NC': net_pages.setdefault(n, set()).add(i)
        for n, *_ in B.lab: net_pages.setdefault(n, set()).add(i)

def fmt(v):
    v = round(v, 4)
    return str(int(v)) if abs(v - round(v)) < 1e-6 else f'{v:.4f}'.rstrip('0').rstrip('.')

def emit_page(i, pg, sheet_uuid, block_uuid):
    items, libs = [], set()
    pwrn = 0
    for B in pg['blocks']:
        ox, oy = B.off
        for ref, x, y, r, _ in B.sym:
            p = PART[ref]; libs.add(p['lib'])
            X, Y = x + ox, y + oy
            is_flag = p['lib'] == 'power:PWR_FLAG'
            two = is_2pin(p)
            mnx, mny, mxx, mxy = bbox_lib(p['lib'])
            if two:
                vert = r in (0, 180) and abs(mxy - mny) > abs(mxx - mnx) or r in (90, 270) and abs(mxx - mnx) > abs(mxy - mny)
                if vert:
                    rp, vp_ = (X + 2.54, Y - 1.27, 'left'), (X + 2.54, Y + 1.27, 'left')
                else:
                    rp, vp_ = (X, Y - 3.3, None), (X, Y + 3.3, None)
            else:
                hy = max(abs(mxy), abs(mny)) if r in (0, 180) else max(abs(mxx), abs(mnx))
                rp, vp_ = (X, Y - hy - 1.6, None), (X, Y + hy + 1.6, None)
            def prop(k, v, pos, hide=False):
                j = f' (justify {pos[2]})' if pos[2] else ''
                fa = r if r in (90, 270) else 0
                return f'(property "{k}" "{v}" (at {fmt(pos[0])} {fmt(pos[1])} {fa}) (effects (font (size 1.27 1.27)){j}{" hide" if hide else ""}))'
            props = [prop('Reference', ref, rp, is_flag), prop('Value', p['value'], vp_),
                     prop('Footprint', p['fp'], (X, Y, None), True), prop('Datasheet', '~', (X, Y, None), True)]
            if p['mpn']: props.append(prop('MPN', p['mpn'].replace('"', "'"), (X, Y, None), True))
            if p['desc'] and not two:
                props.append(prop('Note', en(p['desc']), (vp_[0], vp_[1] + 2.54, None)))
            pinl = ' '.join(f'(pin "{q["num"]}" (uuid {U()}))' for q in sym_pins(symdef(p['lib'])))
            items.append(f'(symbol (lib_id "{p["lib"]}") (at {fmt(X)} {fmt(Y)} {r}) (unit 1) (in_bom {"no" if is_flag else "yes"}) (on_board {"no" if is_flag else "yes"}) (dnp {"yes" if p["dnp"] else "no"}) (uuid {U()}) '
                         + ' '.join(props) + ' ' + pinl + f' (instances (project "{PROJ}" (path "/{ROOT_UUID}/{block_uuid}" (reference "{ref}") (unit 1)))))')
        for x1, y1, x2, y2 in B.wire:
            items.append(f'(wire (pts (xy {fmt(x1 + ox)} {fmt(y1 + oy)}) (xy {fmt(x2 + ox)} {fmt(y2 + oy)})) (stroke (width 0) (type default)) (uuid {U()}))')
        for x, y in B.junc:
            items.append(f'(junction (at {fmt(x + ox)} {fmt(y + oy)}) (diameter 0) (color 0 0 0 0) (uuid {U()}))')
        for x, y in B.nc:
            items.append(f'(no_connect (at {fmt(x + ox)} {fmt(y + oy)}) (uuid {U()}))')
        for net, x, y, r in B.pwr:
            lib = D.POWER_NETS[net]; libs.add(lib); pwrn += 1
            pref_ = f'#PWR{i + 1:02d}{pwrn:03d}'
            X, Y = x + ox, y + oy
            vy = Y + (3.8 if net == 'GND' and r == 0 else (-3.8 if r == 0 else 0))
            vx = X + (3.8 if r == 270 else (-3.8 if r == 90 else 0))
            if r == 180: vy = Y + 3.8
            items.append(f'(symbol (lib_id "{lib}") (at {fmt(X)} {fmt(Y)} {r}) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {U()}) '
                         f'(property "Reference" "{pref_}" (at {fmt(X)} {fmt(Y)} 0) (effects (font (size 1.27 1.27)) hide)) '
                         f'(property "Value" "{net}" (at {fmt(vx)} {fmt(vy)} 0) (effects (font (size 1.0 1.0)))) '
                         f'(property "Footprint" "" (at {fmt(X)} {fmt(Y)} 0) (effects (font (size 1.27 1.27)) hide)) '
                         f'(property "Datasheet" "" (at {fmt(X)} {fmt(Y)} 0) (effects (font (size 1.27 1.27)) hide)) '
                         f'(pin "1" (uuid {U()})) (instances (project "{PROJ}" (path "/{ROOT_UUID}/{block_uuid}" (reference "{pref_}") (unit 1)))))')
        for net, x, y, a in B.lab:
            X, Y = x + ox, y + oy
            just = 'left' if a in (0, 90) else 'right'
            if len(net_pages.get(net, ())) > 1:
                items.append(f'(global_label "{net}" (shape passive) (at {fmt(X)} {fmt(Y)} {a}) (fields_autoplaced) (effects (font (size 1.27 1.27)) (justify {just})) (uuid {U()}) '
                             f'(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {fmt(X)} {fmt(Y)} 0) (effects (font (size 1.27 1.27)) hide)))')
            else:
                items.append(f'(label "{net}" (at {fmt(X)} {fmt(Y)} {a}) (fields_autoplaced) (effects (font (size 1.27 1.27)) (justify {just} bottom)) (uuid {U()}))')
        # block caption
        bx0, by0, bx1, by1 = block_bbox(B)
        items.append(f'(text "{B.name}" (at {fmt(bx0 + ox)} {fmt(by0 + oy - 0.5)} 0) (effects (font (size 1.8 1.8) bold) (justify left bottom)) (uuid {U()}))')
    libtxt = '\n'.join(dump(OLD.lib_symbol_entry(l), 1) for l in sorted(libs))
    title = f'(title_block (title "DualESS PMS Carrier Rev0 - {pg["title"]}") (date "2026-12-16") (rev "0a") (company "Synergy / EWP DualESS") (comment 1 "Generated from design.py (wired layout)"))'
    return f'(kicad_sch (version 20230121) (generator eeschema) (uuid {sheet_uuid}) (paper "A3") {title}\n(lib_symbols\n{libtxt})\n' + '\n'.join(items) + f'\n(sheet_instances (path "/" (page "{i + 2}"))))\n'

# name pages
cnt = {}
tot = {}
for pg in pages: tot[pg['sheet']] = tot.get(pg['sheet'], 0) + 1
for pg in pages:
    cnt[pg['sheet']] = cnt.get(pg['sheet'], 0) + 1
    k = cnt[pg['sheet']]
    pg['title'] = pg['sheet'] if tot[pg['sheet']] == 1 else f"{pg['sheet']} {k}/{tot[pg['sheet']]}"
    pg['file'] = pg['sheet'].lower() + ('' if tot[pg['sheet']] == 1 else f'_{k}') + '.kicad_sch'

for f in os.listdir(OUT):
    if f.endswith('.kicad_sch'): os.remove(os.path.join(OUT, f))
root_items = []
for i, pg in enumerate(pages):
    su, bu = U(), U()
    open(f'{OUT}/{pg["file"]}', 'w').write(emit_page(i, pg, su, bu))
    col, row = i % 5, i // 5
    x, y = 25.4 + col * 76.2, 40.64 + row * 45.72
    root_items.append(f'(sheet (at {x} {y}) (size 63.5 30.48) (fields_autoplaced) (stroke (width 0.1524) (type solid)) (fill (color 0 0 0 0.0000)) (uuid {bu}) '
                      f'(property "Sheetname" "{pg["title"]}" (at {x} {y - 0.7} 0) (effects (font (size 1.5 1.5)) (justify left bottom))) '
                      f'(property "Sheetfile" "{pg["file"]}" (at {x} {y + 31.1} 0) (effects (font (size 1.27 1.27)) (justify left top))) '
                      f'(instances (project "{PROJ}" (path "/{ROOT_UUID}" (page "{i + 2}")))))')
notes = OLDNOTES = [
    'DualESS PMS Carrier Board Rev0  (all sheets A3, wired layout generated from design.py)',
    'MCU: TI LAUNCHXL-F28P65X on BoosterPack site1+2 (J101-J104), S4=UP',
    'Metering 3x AMC131M03 | Comms 3x ISOW1044 + W5500 | Interlock: PCS_EN = GPIO AND WDOK -> K7/K8',
    'Rev0a: hall sensors LEM HTR 300-SB x6 via pluggable 12P (+15 I 0V -15), +-15V TEN 6-2423WIN, grid input pluggable 4P R S T Earth',
]
for j, t in enumerate(notes):
    root_items.append(f'(text "{t}" (at 25.4 {20 + j * 5} 0) (effects (font (size 2 2)) (justify left bottom)) (uuid {U()}))')
root = f'(kicad_sch (version 20230121) (generator eeschema) (uuid {ROOT_UUID}) (paper "A3") (title_block (title "DualESS PMS Carrier Rev0") (date "2026-12-16") (rev "0a") (company "Synergy / EWP DualESS"))\n(lib_symbols)\n' + \
       '\n'.join(root_items) + f'\n(sheet_instances (path "/" (page "1"))))\n'
open(f'{OUT}/{PROJ}.kicad_sch', 'w').write(root)
print('pages', len(pages), [p['title'] for p in pages])
